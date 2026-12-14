from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from db_neon import (
    AdministradorNeon,
    ContextoUsuarioAutenticado,
    _construir_contexto_interno,
    obtener_db,
)

# Configuracion Argon2id recomendada para produccion
_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MB
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

# Hash dummy valido para mitigar ataques de temporizacion si el usuario no existe
_DUMMY_HASH = _HASHER.hash("nexluk-dummy-password-timing-guard")

MENSAJE_CREDENCIALES_INVALIDAS = "Usuario o contraseña incorrectos."


@dataclass(frozen=True)
class ResultadoLogin:
    ok: bool
    mensaje: str
    token: Optional[str] = None
    contexto: Optional[ContextoUsuarioAutenticado] = None
    nombre_completo: Optional[str] = None


def generar_hash_password(password_plano: str) -> str:
    """Genera un hash Argon2id seguro para almacenar en nexluk.usuarios."""
    if not password_plano or len(password_plano) < 8:
        raise ValueError("La contraseña debe tener al menos 8 caracteres.")
    return _HASHER.hash(password_plano)


def verificar_password(hash_guardado: str, password_plano: str) -> bool:
    """Verifica una contraseña en texto plano contra un hash Argon2."""
    try:
        return _HASHER.verify(hash_guardado, password_plano)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_token_sesion(token_plano: str) -> str:
    """Convierte el token de sesion en un SHA-256 hexadecimal de 64 caracteres."""
    return hashlib.sha256(token_plano.encode("utf-8")).hexdigest()


class ServicioAuthNeon:
    """Gestiona autenticacion, sesiones y bitacora usando fn_auth_* en Neon."""

    def __init__(self, db: Optional[AdministradorNeon] = None) -> None:
        self._db = db or obtener_db()

    def _registrar_acceso(
        self,
        conn,
        *,
        usuario_id: Optional[UUID],
        username_intentado: str,
        evento: str,
        resultado: str,
        direccion_ip: Optional[str] = None,
        detalle: Optional[str] = None,
    ) -> None:
        conn.execute(
            """
            SELECT nexluk.fn_auth_registrar_acceso(
                %s::uuid,
                %s::text,
                %s::text,
                %s::text,
                %s::inet,
                %s::text
            )
            """,
            (
                str(usuario_id) if usuario_id else None,
                username_intentado,
                evento,
                resultado,
                direccion_ip,
                detalle,
            ),
        )

    def iniciar_sesion(
        self,
        username: str,
        password: str,
        *,
        duracion_horas: int = 12,
        direccion_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> ResultadoLogin:
        username_limpio = (username or "").strip()
        if not username_limpio or not password:
            return ResultadoLogin(ok=False, mensaje=MENSAJE_CREDENCIALES_INVALIDAS)

        with self._db.transaccion_auth() as conn:
            fila = conn.execute(
                "SELECT * FROM nexluk.fn_auth_obtener_usuario(%s::text)",
                (username_limpio,),
            ).fetchone()

            if not fila:
                verificar_password(_DUMMY_HASH, password)
                self._registrar_acceso(
                    conn,
                    usuario_id=None,
                    username_intentado=username_limpio,
                    evento="login",
                    resultado="fallido",
                    direccion_ip=direccion_ip,
                    detalle="Usuario no encontrado",
                )
                return ResultadoLogin(ok=False, mensaje=MENSAJE_CREDENCIALES_INVALIDAS)

            usuario_id: UUID = fila["usuario_id"]
            activo: bool = bool(fila["activo"])
            password_hash: str = fila["password_hash"]
            rol_nombre: str = fila["rol_nombre"]
            nombre_completo: Optional[str] = fila["nombre_completo"]
            username_real: str = fila["username"]

            if not activo:
                verificar_password(_DUMMY_HASH, password)
                self._registrar_acceso(
                    conn,
                    usuario_id=usuario_id,
                    username_intentado=username_limpio,
                    evento="login",
                    resultado="bloqueado",
                    direccion_ip=direccion_ip,
                    detalle="Cuenta inactiva",
                )
                return ResultadoLogin(ok=False, mensaje="Tu cuenta se encuentra inactiva.")

            if not verificar_password(password_hash, password):
                self._registrar_acceso(
                    conn,
                    usuario_id=usuario_id,
                    username_intentado=username_limpio,
                    evento="login",
                    resultado="fallido",
                    direccion_ip=direccion_ip,
                    detalle="Password invalido",
                )
                return ResultadoLogin(ok=False, mensaje=MENSAJE_CREDENCIALES_INVALIDAS)

            token_plano = secrets.token_urlsafe(32)
            token_sha256 = hash_token_sesion(token_plano)
            expira_en = datetime.now(timezone.utc) + timedelta(hours=duracion_horas)

            res_sesion = conn.execute(
                """
                SELECT nexluk.fn_auth_crear_sesion(
                    %s::uuid,
                    %s::text,
                    %s::timestamptz,
                    %s::text
                ) AS sesion_id
                """,
                (str(usuario_id), token_sha256, expira_en, user_agent),
            ).fetchone()

            sesion_id: UUID = res_sesion["sesion_id"]

            self._registrar_acceso(
                conn,
                usuario_id=usuario_id,
                username_intentado=username_real,
                evento="login",
                resultado="exitoso",
                direccion_ip=direccion_ip,
                detalle="Sesion iniciada",
            )

            contexto = _construir_contexto_interno(
                usuario_id=usuario_id,
                rol=rol_nombre,
                sesion_id=sesion_id,
                username=username_real,
            )

            return ResultadoLogin(
                ok=True,
                mensaje="Inicio de sesión exitoso.",
                token=token_plano,
                contexto=contexto,
                nombre_completo=nombre_completo,
            )

    def validar_sesion(self, token_plano: str) -> Optional[ContextoUsuarioAutenticado]:
        """Valida un token activo en Neon y reconstruye el contexto autenticado."""
        if not token_plano:
            return None

        token_sha256 = hash_token_sesion(token_plano)
        with self._db.transaccion_auth() as conn:
            fila = conn.execute(
                "SELECT * FROM nexluk.fn_auth_validar_sesion(%s::text)",
                (token_sha256,),
            ).fetchone()

            if not fila:
                return None

            return _construir_contexto_interno(
                usuario_id=fila["usuario_id"],
                rol=fila["rol_nombre"],
                sesion_id=fila["sesion_id"],
                username=fila["username"],
            )

    def cerrar_sesion(
        self,
        token_plano: str,
        *,
        usuario_id: Optional[UUID] = None,
        username: Optional[str] = None,
        direccion_ip: Optional[str] = None,
    ) -> bool:
        """Revoca la sesion en Neon y registra el cierre en la bitacora."""
        if not token_plano:
            return False

        token_sha256 = hash_token_sesion(token_plano)
        with self._db.transaccion_auth() as conn:
            res = conn.execute(
                "SELECT nexluk.fn_auth_revocar_sesion(%s::text) AS revocada",
                (token_sha256,),
            ).fetchone()
            revocada = bool(res and res["revocada"])

            if revocada:
                self._registrar_acceso(
                    conn,
                    usuario_id=usuario_id,
                    username_intentado=username or "",
                    evento="logout",
                    resultado="exitoso",
                    direccion_ip=direccion_ip,
                    detalle="Sesion revocada por el usuario",
                )
            return revocada