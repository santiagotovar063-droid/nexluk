"""
boveda_neon.py

Reemplazo de BovedaSQL sobre Neon PostgreSQL con Row Level Security (RLS).
Mantiene las mismas firmas y formatos de retorno (tuplas) que memoria_sql.py
para integrarse con app.py sin romper el flujo existente.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from db_neon import AdministradorNeon, ContextoUsuarioAutenticado, obtener_db


def _formatear_fecha(valor: Any) -> str:
    if isinstance(valor, datetime):
        dt = valor.astimezone() if valor.tzinfo else valor
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    return str(valor or "")


class BovedaNeon:
    """Repositorio de auditorias, entidades y hallazgos aislado por usuario via RLS."""

    def __init__(
        self,
        contexto: ContextoUsuarioAutenticado,
        db: Optional[AdministradorNeon] = None,
    ) -> None:
        if contexto is None:
            raise ValueError("Se requiere un ContextoUsuarioAutenticado para usar BovedaNeon.")
        self._contexto = contexto
        self._db = db or obtener_db()

    # METODOS DE ESCRITURA

    def guardar_registro(
        self,
        archivo: str,
        modo: str,
        analisis_completo: str,
        resumen_ejecutivo: str = "",
        nivel_riesgo: str = "Medio",
    ) -> str:
        """Guarda la auditoria en nexluk.auditorias y devuelve su UUID como texto."""
        titulo = (archivo or "Auditoria sin titulo")[:255]
        with self._db.transaccion_autenticada(self._contexto) as conn:
            fila = conn.execute(
                """
                INSERT INTO nexluk.auditorias (
                    id,
                    usuario_id,
                    titulo,
                    archivo_principal,
                    modo,
                    resumen_ejecutivo,
                    nivel_riesgo,
                    analisis_completo
                )
                VALUES (
                    gen_random_uuid(),
                    %s::uuid,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s
                )
                RETURNING id
                """,
                (
                    str(self._contexto.usuario_id),
                    titulo,
                    archivo,
                    modo,
                    resumen_ejecutivo,
                    nivel_riesgo,
                    analisis_completo,
                ),
            ).fetchone()
            return str(fila["id"])

    def guardar_entidades(self, auditoria_id: str, datos_escudo: dict) -> None:
        """Guarda correos, IPs y URLs detectados por el Escudo bajo el usuario activo."""
        if not datos_escudo:
            return

        registros = []
        for correo in datos_escudo.get("correos", []):
            val = str(correo).strip()
            if val:
                registros.append(("correo", val, val.lower()))

        for ip_info in datos_escudo.get("ips", []):
            ip_val = ip_info.get("ip") if isinstance(ip_info, dict) else ip_info
            val = str(ip_val or "").strip()
            if val:
                registros.append(("ip", val, val))

        for enlace_info in datos_escudo.get("enlaces", []):
            url_val = enlace_info.get("url") if isinstance(enlace_info, dict) else enlace_info
            val = str(url_val or "").strip()
            if val:
                registros.append(("url", val, val.lower()))

        if not registros:
            return

        with self._db.transaccion_autenticada(self._contexto) as conn:
            for tipo, valor, valor_norm in registros:
                conn.execute(
                    """
                    INSERT INTO nexluk.entidades (
                        id,
                        usuario_id,
                        auditoria_id,
                        tipo_entidad,
                        valor,
                        valor_normalizado
                    )
                    VALUES (gen_random_uuid(), %s::uuid, %s::uuid, %s, %s, %s)
                    """,
                    (str(self._contexto.usuario_id), str(auditoria_id), tipo, valor, valor_norm),
                )

    def guardar_hallazgos_ia(self, auditoria_id: str, lista_hallazgos: list) -> None:
        """Guarda los hallazgos detectados por la IA en nexluk.hallazgos_ia."""
        if not lista_hallazgos:
            return

        with self._db.transaccion_autenticada(self._contexto) as conn:
            for item in lista_hallazgos:
                detalle = str(item.get("detalle", "")).strip()
                if not detalle:
                    continue
                categoria = str(item.get("categoria", "General"))
                importancia = str(item.get("importancia", "Media"))
                recomendacion = item.get("recomendacion")

                conn.execute(
                    """
                    INSERT INTO nexluk.hallazgos_ia (
                        id,
                        usuario_id,
                        auditoria_id,
                        categoria,
                        importancia,
                        detalle,
                        recomendacion
                    )
                    VALUES (gen_random_uuid(), %s::uuid, %s::uuid, %s, %s, %s, %s)
                    """,
                    (
                        str(self._contexto.usuario_id),
                        str(auditoria_id),
                        categoria,
                        importancia,
                        detalle,
                        recomendacion,
                    ),
                )

    # METODOS DE LECTURA Y BUSQUEDA

    def obtener_historial(self) -> list[tuple]:
        """Devuelve (id, fecha, archivo, modo, nivel_riesgo) igual que BovedaSQL."""
        with self._db.transaccion_autenticada(self._contexto) as conn:
            filas = conn.execute(
                """
                SELECT id, fecha_creacion, archivo_principal, modo, nivel_riesgo
                FROM nexluk.auditorias
                ORDER BY fecha_creacion DESC
                """
            ).fetchall()

        return [
            (
                str(r["id"]),
                _formatear_fecha(r["fecha_creacion"]),
                r["archivo_principal"],
                r["modo"],
                r["nivel_riesgo"],
            )
            for r in filas
        ]

    def obtener_hallazgos_importantes(
        self,
        auditoria_id: Optional[str] = None,
        solo_alta: bool = False,
    ) -> list[tuple]:
        """Devuelve (id, archivo, categoria, importancia, detalle, fecha_registro)."""
        query = """
            SELECT
                h.id,
                a.archivo_principal,
                h.categoria,
                h.importancia,
                h.detalle,
                h.fecha_registro
            FROM nexluk.hallazgos_ia h
            JOIN nexluk.auditorias a ON h.auditoria_id = a.id
            WHERE 1=1
        """
        params: list[Any] = []

        if auditoria_id is not None:
            query += " AND h.auditoria_id = %s::uuid"
            params.append(str(auditoria_id))

        if solo_alta:
            query += " AND LOWER(h.importancia) = 'alta'"

        query += " ORDER BY h.fecha_registro DESC"

        with self._db.transaccion_autenticada(self._contexto) as conn:
            filas = conn.execute(query, params).fetchall()

        return [
            (
                str(r["id"]),
                r["archivo_principal"],
                r["categoria"],
                r["importancia"],
                r["detalle"],
                _formatear_fecha(r["fecha_registro"]),
            )
            for r in filas
        ]

    def buscar_en_hallazgos(self, palabra_clave: str) -> list[tuple]:
        """Busca por palabra clave (insensible a mayusculas) en detalle o categoria."""
        patron = f"%{palabra_clave}%"
        with self._db.transaccion_autenticada(self._contexto) as conn:
            filas = conn.execute(
                """
                SELECT
                    a.archivo_principal,
                    h.categoria,
                    h.importancia,
                    h.detalle,
                    h.fecha_registro
                FROM nexluk.hallazgos_ia h
                JOIN nexluk.auditorias a ON h.auditoria_id = a.id
                WHERE h.detalle ILIKE %s OR h.categoria ILIKE %s
                ORDER BY h.fecha_registro DESC
                """,
                (patron, patron),
            ).fetchall()

        return [
            (
                r["archivo_principal"],
                r["categoria"],
                r["importancia"],
                r["detalle"],
                _formatear_fecha(r["fecha_registro"]),
            )
            for r in filas
        ]