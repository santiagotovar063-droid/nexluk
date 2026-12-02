"""
db_neon.py

Capa centralizada de conexion y aislamiento transaccional RLS
para NexLuk Core sobre PostgreSQL (Neon) con psycopg 3.
"""

from __future__ import annotations

import atexit
import hashlib
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, Literal, Optional
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Carga variables de entorno desde .env solo en desarrollo local
# (en Render, las variables ya existen en os.environ y no se sobrescriben).
load_dotenv(override=False)

RolValido = Literal["administrador", "usuario"]
ROLES_PERMITIDOS = frozenset({"administrador", "usuario"})

# Sello privado de modulo: impide instanciar ContextoUsuarioAutenticado
# arbitrariamente desde formularios o componentes de Streamlit.
_SELLO_BACKEND = object()


class ErrorConfiguracionDB(RuntimeError):
    """Falta o es invalida la configuracion de conexion a Neon."""


class ErrorContextoNoAutorizado(PermissionError):
    """Se intento ejecutar una operacion protegida sin identidad backend valida."""


@dataclass(frozen=True)
class ContextoUsuarioAutenticado:
    """
    Identidad autenticada y validada por el backend contra Neon.
    Solo debe crearse mediante funciones confiables de este modulo
    (por ejemplo, validar_sesion_backend).
    """

    usuario_id: UUID
    rol: RolValido
    sesion_id: UUID
    username: str
    nombre_completo: Optional[str]
    _sello: object

    def __post_init__(self) -> None:
        if self._sello is not _SELLO_BACKEND:
            raise ErrorContextoNoAutorizado(
                "ContextoUsuarioAutenticado solo puede ser emitido por el backend de autenticacion."
            )
        if not isinstance(self.usuario_id, UUID):
            raise ErrorContextoNoAutorizado("usuario_id debe ser un UUID valido.")
        if not isinstance(self.sesion_id, UUID):
            raise ErrorContextoNoAutorizado("sesion_id debe ser un UUID valido.")
        if self.rol not in ROLES_PERMITIDOS:
            raise ErrorContextoNoAutorizado(f"Rol no permitido en contexto RLS: {self.rol!r}")

    @property
    def es_administrador(self) -> bool:
        return self.rol == "administrador"


def _construir_contexto_interno(
    *,
    usuario_id: UUID | str,
    rol: str,
    sesion_id: UUID | str,
    username: str,
    nombre_completo: Optional[str] = None,
) -> ContextoUsuarioAutenticado:
    """Fabrica interna reservada para la capa de autenticacion confiable."""
    uid = usuario_id if isinstance(usuario_id, UUID) else UUID(str(usuario_id))
    sid = sesion_id if isinstance(sesion_id, UUID) else UUID(str(sesion_id))
    rol_norm = str(rol).strip().lower()
    if rol_norm not in ROLES_PERMITIDOS:
        raise ErrorContextoNoAutorizado(f"Rol desconocido devuelto por BD: {rol!r}")

    return ContextoUsuarioAutenticado(
        usuario_id=uid,
        rol=rol_norm,  # type: ignore[arg-type]
        sesion_id=sid,
        username=str(username),
        nombre_completo=nombre_completo,
        _sello=_SELLO_BACKEND,
    )


def hashear_token_sesion(token_plano: str) -> str:
    """Calcula el SHA-256 hexadecimal (64 chars) para consultar nexluk.sesiones.token_hash."""
    if not token_plano or not isinstance(token_plano, str):
        raise ErrorContextoNoAutorizado("Token de sesion vacio o invalido.")
    return hashlib.sha256(token_plano.encode("utf-8")).hexdigest()


def _obtener_dsn_runtime() -> str:
    dsn = os.getenv("NEXLUK_DATABASE_URL", "").strip()
    if not dsn:
        raise ErrorConfiguracionDB(
            "Variable de entorno NEXLUK_DATABASE_URL no definida. "
            "Configura la cadena de conexion del rol nexluk_runtime."
        )
    # Validacion defensiva: evitar conectar accidentalmente como propietario en runtime.
    if "neondb_owner" in dsn:
        raise ErrorConfiguracionDB(
            "Bloqueado por seguridad: NEXLUK_DATABASE_URL no debe usar neondb_owner en runtime."
        )
    return dsn


class AdministradorNeon:
    """
    Administra el pool de conexiones psycopg 3 hacia Neon y garantiza
    transacciones explicitas con inyeccion de contexto RLS por transaccion.
    """

    def __init__(
        self,
        dsn: Optional[str] = None,
        *,
        min_size: Optional[int] = None,
        max_size: Optional[int] = None,
        connect_timeout: Optional[int] = None,
        max_idle: Optional[float] = None,
        max_lifetime: Optional[float] = None,
    ) -> None:
        self._dsn = dsn or _obtener_dsn_runtime()
        self._min_size = min_size if min_size is not None else int(os.getenv("NEXLUK_DB_POOL_MIN", "1"))
        self._max_size = max_size if max_size is not None else int(os.getenv("NEXLUK_DB_POOL_MAX", "5"))
        self._connect_timeout = (
            connect_timeout if connect_timeout is not None else int(os.getenv("NEXLUK_DB_CONNECT_TIMEOUT", "10"))
        )
        self._max_idle = max_idle if max_idle is not None else float(os.getenv("NEXLUK_DB_MAX_IDLE", "300"))
        self._max_lifetime = (
            max_lifetime if max_lifetime is not None else float(os.getenv("NEXLUK_DB_MAX_LIFETIME", "1800"))
        )

        # Compatibilidad con Neon PgBouncer (modo transaccion):
        # - autocommit=False siempre
        # - prepare_threshold=None desactiva prepared statements a nivel de servidor
        # - sslmode=require fuerza cifrado TLS
        self._pool = ConnectionPool(
            conninfo=self._dsn,
            min_size=self._min_size,
            max_size=self._max_size,
            max_idle=self._max_idle,
            max_lifetime=self._max_lifetime,
            open=True,
            check=ConnectionPool.check_connection,
            kwargs={
                "autocommit": False,
                "prepare_threshold": None,
                "connect_timeout": self._connect_timeout,
                "sslmode": "require",
                "row_factory": dict_row,
            },
        )

    def cerrar(self) -> None:
        """Cierra ordenadamente el pool y libera todas las conexiones."""
        if self._pool and not self._pool.closed:
            self._pool.close()

    @contextmanager
    def transaccion_auth(self) -> Iterator[psycopg.Connection]:
        """
        Transaccion explicita SIN contexto de usuario (fail-closed para tablas de negocio).
        Usar UNICAMENTE para invocar funciones SECURITY DEFINER fn_auth_*.
        Ejecuta COMMIT al finalizar correctamente y ROLLBACK ante cualquier excepcion.
        """
        with self._pool.connection() as conn:
            if conn.autocommit:
                raise RuntimeError("No se permite autocommit en transacciones de NexLuk.")
            with conn.transaction():
                yield conn

    @contextmanager
    def transaccion_autenticada(
        self,
        contexto: ContextoUsuarioAutenticado,
    ) -> Iterator[psycopg.Connection]:
        """
        Transaccion explicita protegida por RLS.
        1. Valida que el contexto provenga del backend de autenticacion.
        2. Inyecta app.current_user_id y app.current_user_role con set_config(..., true).
        3. Garantiza COMMIT si no hay errores y ROLLBACK ante cualquier excepcion.
        4. Devuelve la conexion limpia al pool al salir del bloque.
        """
        if not isinstance(contexto, ContextoUsuarioAutenticado) or contexto._sello is not _SELLO_BACKEND:
            raise ErrorContextoNoAutorizado(
                "Operacion rechazada: se requiere un ContextoUsuarioAutenticado valido."
            )

        with self._pool.connection() as conn:
            if conn.autocommit:
                raise RuntimeError("No se permite autocommit en transacciones protegidas por RLS.")
            with conn.transaction():
                # El tercer parametro `true` equivale a SET LOCAL:
                # el valor expira automaticamente al finalizar la transaccion (COMMIT o ROLLBACK).
                conn.execute(
                    """
                    SELECT
                        set_config('app.current_user_id', %s, true),
                        set_config('app.current_user_role', %s, true)
                    """,
                    (str(contexto.usuario_id), contexto.rol),
                )
                yield conn

    def validar_sesion_backend(self, token_plano: str) -> Optional[ContextoUsuarioAutenticado]:
        """
        Valida un token de sesion contra nexluk.fn_auth_validar_sesion en Neon
        y construye un ContextoUsuarioAutenticado confiable si la sesion sigue vigente.
        """
        token_hash = hashear_token_sesion(token_plano)
        with self.transaccion_auth() as conn:
            fila = conn.execute(
                """
                SELECT sesion_id, usuario_id, username, nombre_completo, rol_nombre
                FROM nexluk.fn_auth_validar_sesion(%s)
                """,
                (token_hash,),
            ).fetchone()

        if not fila:
            return None

        return _construir_contexto_interno(
            usuario_id=fila["usuario_id"],
            rol=fila["rol_nombre"],
            sesion_id=fila["sesion_id"],
            username=fila["username"],
            nombre_completo=fila["nombre_completo"],
        )

    def verificar_salud(self) -> dict:
        """Comprueba conectividad, rol activo y comportamiento fail-closed sin contexto."""
        with self.transaccion_auth() as conn:
            fila = conn.execute(
                """
                SELECT
                    current_user AS rol_postgres,
                    nexluk.ctx_user_id() AS ctx_user_id,
                    nexluk.ctx_is_admin() AS ctx_is_admin
                """
            ).fetchone()
        return dict(fila) if fila else {}


# Singleton thread-safe para compartir un solo pool por proceso (Render y local)
_LOCK_POOL = threading.Lock()
_INSTANCIA_NEON: Optional[AdministradorNeon] = None


def obtener_db() -> AdministradorNeon:
    """Devuelve la instancia singleton de AdministradorNeon."""
    global _INSTANCIA_NEON
    if _INSTANCIA_NEON is None:
        with _LOCK_POOL:
            if _INSTANCIA_NEON is None:
                _INSTANCIA_NEON = AdministradorNeon()
                atexit.register(_INSTANCIA_NEON.cerrar)
    return _INSTANCIA_NEON