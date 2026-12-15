"""
boveda_neon.py

Repositorio de auditorias, documentos, entidades, hallazgos, conversaciones
y memoria contextual sobre Neon PostgreSQL con Row Level Security (RLS).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from typing import Any, Optional, Union

from db_neon import AdministradorNeon, ContextoUsuarioAutenticado, obtener_db


_STOPWORDS = {
    "para", "como", "pero", "este", "esta", "estos", "estas", "sobre", "entre",
    "cuando", "donde", "quien", "cual", "unos", "unas", "unos", "desde", "hasta",
    "todo", "toda", "todos", "todas", "tiene", "tienen", "habia", "habian",
    "acuerdas", "recuerdas", "documento", "documentos", "archivo", "archivos",
    "menciono", "dijo", "vimos", "revisamos", "quedamos", "acuerdo", "pdf",
    "docx", "xlsx", "txt", "expediente", "auditoria", "revision", "formato",
}


def calcular_sha256(contenido: Union[bytes, bytearray, str]) -> str:
    """Calcula el hash SHA-256 (64 caracteres hex) de bytes o texto."""
    if isinstance(contenido, str):
        data = contenido.encode("utf-8", errors="ignore")
    else:
        data = bytes(contenido)
    return hashlib.sha256(data).hexdigest()


def _formatear_fecha(valor: Any) -> str:
    if isinstance(valor, datetime):
        dt = valor.astimezone() if valor.tzinfo else valor
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    return str(valor or "")


def _extraer_terminos(texto: str, max_terminos: int = 6) -> list[str]:
    """Extrae palabras clave significativas (sin stopwords) para busqueda contextual."""
    if not texto:
        return []
    tokens = re.findall(r"[A-Za-z0-9_áéíóúÁÉÍÓÚñÑ]{4,}", texto.lower())
    vistos: set[str] = set()
    resultado: list[str] = []
    for tok in tokens:
        if tok in _STOPWORDS or tok in vistos:
            continue
        vistos.add(tok)
        resultado.append(tok)
        if len(resultado) >= max_terminos:
            break
    return resultado


def _normalizar_rol_mensaje(rol: str) -> str:
    mapa = {
        "user": "usuario",
        "usuario": "usuario",
        "assistant": "assistant",
        "asistente": "assistant",
        "system": "system",
        "sistema": "system",
    }
    return mapa.get((rol or "usuario").strip().lower(), "usuario")


class BovedaNeon:
    """Repositorio multiusuario aislado via RLS sobre Neon PostgreSQL."""

    def __init__(
        self,
        contexto: ContextoUsuarioAutenticado,
        db: Optional[AdministradorNeon] = None,
    ) -> None:
        if contexto is None:
            raise ValueError("Se requiere un ContextoUsuarioAutenticado para usar BovedaNeon.")
        self._contexto = contexto
        self._db = db or obtener_db()

    # =========================================================================
    # METODOS BASE (COMPATIBLES CON BovedaSQL)
    # =========================================================================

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

    # =========================================================================
    # FASE 1: DOCUMENTOS, SEGUIMIENTO, CONVERSACIONES Y MEMORIA CONTEXTUAL
    # =========================================================================

    def guardar_documento(
        self,
        auditoria_id: str,
        nombre_archivo: str,
        extension: str = "",
        tipo_mime: str = "",
        tamano_bytes: int = 0,
        hash_sha256: Optional[str] = None,
        texto_extraido: str = "",
        metadatos: Optional[dict] = None,
        estado_extraccion: str = "completado",
    ) -> str:
        """Registra el documento procesado con su huella SHA-256 y texto extraido."""
        ext = (extension or os.path.splitext(nombre_archivo or "")[1].lstrip(".")).lower()[:32]
        tam = max(0, int(tamano_bytes or 0))
        sha = (hash_sha256 or (calcular_sha256(texto_extraido) if texto_extraido else None))
        texto_limpio = (texto_extraido or "")[:200000]

        with self._db.transaccion_autenticada(self._contexto) as conn:
            fila = conn.execute(
                """
                INSERT INTO nexluk.documentos (
                    id,
                    usuario_id,
                    auditoria_id,
                    nombre_archivo,
                    extension,
                    tipo_mime,
                    tamano_bytes,
                    hash_sha256,
                    texto_extraido,
                    metadatos,
                    estado_extraccion
                )
                VALUES (
                    gen_random_uuid(),
                    %s::uuid,
                    %s::uuid,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s,
                    %s::jsonb,
                    %s
                )
                RETURNING id
                """,
                (
                    str(self._contexto.usuario_id),
                    str(auditoria_id),
                    (nombre_archivo or "sin_nombre")[:255],
                    ext or None,
                    (tipo_mime or None),
                    tam,
                    sha,
                    texto_limpio or None,
                    json.dumps(metadatos or {}, ensure_ascii=False),
                    estado_extraccion,
                ),
            ).fetchone()
            return str(fila["id"])

    def crear_conversacion(
        self,
        titulo: str = "Consulta general",
        auditoria_id: Optional[str] = None,
    ) -> str:
        """Crea un hilo de conversacion ligado opcionalmente a una auditoria."""
        with self._db.transaccion_autenticada(self._contexto) as conn:
            fila = conn.execute(
                """
                INSERT INTO nexluk.conversaciones (
                    id,
                    usuario_id,
                    auditoria_id,
                    titulo,
                    estado
                )
                VALUES (gen_random_uuid(), %s::uuid, %s::uuid, %s, 'activa')
                RETURNING id
                """,
                (
                    str(self._contexto.usuario_id),
                    str(auditoria_id) if auditoria_id else None,
                    (titulo or "Consulta general")[:255],
                ),
            ).fetchone()
            return str(fila["id"])

    def guardar_mensaje(
        self,
        conversacion_id: str,
        rol: str,
        contenido: str,
        modelo_ia: Optional[str] = None,
        metadatos: Optional[dict] = None,
    ) -> str:
        """Guarda un mensaje en nexluk.mensajes normalizando el rol al CHECK de Neon."""
        rol_valido = _normalizar_rol_mensaje(rol)
        with self._db.transaccion_autenticada(self._contexto) as conn:
            fila = conn.execute(
                """
                INSERT INTO nexluk.mensajes (
                    id,
                    conversacion_id,
                    usuario_id,
                    rol,
                    contenido,
                    modelo_ia,
                    metadatos
                )
                VALUES (
                    gen_random_uuid(),
                    %s::uuid,
                    %s::uuid,
                    %s,
                    %s,
                    %s,
                    %s::jsonb
                )
                RETURNING id
                """,
                (
                    str(conversacion_id),
                    str(self._contexto.usuario_id),
                    rol_valido,
                    str(contenido or "").strip(),
                    modelo_ia,
                    json.dumps(metadatos or {}, ensure_ascii=False),
                ),
            ).fetchone()
            conn.execute(
                """
                UPDATE nexluk.conversaciones
                SET fecha_actualizacion = now()
                WHERE id = %s::uuid
                """,
                (str(conversacion_id),),
            )
            return str(fila["id"])

    def obtener_mensajes_conversacion(
        self,
        conversacion_id: str,
        limite: int = 50,
    ) -> list[dict]:
        """Devuelve el historial cronologico de una conversacion."""
        with self._db.transaccion_autenticada(self._contexto) as conn:
            filas = conn.execute(
                """
                SELECT id, rol, contenido, modelo_ia, fecha_creacion
                FROM nexluk.mensajes
                WHERE conversacion_id = %s::uuid
                ORDER BY fecha_creacion ASC
                LIMIT %s
                """,
                (str(conversacion_id), int(limite)),
            ).fetchall()

        return [
            {
                "id": str(r["id"]),
                "rol": r["rol"],
                "contenido": r["contenido"],
                "modelo_ia": r["modelo_ia"],
                "fecha": _formatear_fecha(r["fecha_creacion"]),
            }
            for r in filas
        ]

    def guardar_memoria(
        self,
        categoria: str,
        contenido: str,
        auditoria_id: Optional[str] = None,
        conversacion_id: Optional[str] = None,
        tipo_fuente: str = "auditoria",
        referencia_fuente: Optional[dict] = None,
        importancia: int = 3,
    ) -> str:
        """Guarda un acuerdo, pendiente o hecho relevante en nexluk.memoria_contextual."""
        imp = max(1, min(5, int(importancia or 3)))
        with self._db.transaccion_autenticada(self._contexto) as conn:
            fila = conn.execute(
                """
                INSERT INTO nexluk.memoria_contextual (
                    id,
                    usuario_id,
                    auditoria_id,
                    conversacion_id,
                    categoria,
                    contenido,
                    tipo_fuente,
                    referencia_fuente,
                    importancia,
                    activa
                )
                VALUES (
                    gen_random_uuid(),
                    %s::uuid,
                    %s::uuid,
                    %s::uuid,
                    %s,
                    %s,
                    %s,
                    %s::jsonb,
                    %s,
                    true
                )
                RETURNING id
                """,
                (
                    str(self._contexto.usuario_id),
                    str(auditoria_id) if auditoria_id else None,
                    str(conversacion_id) if conversacion_id else None,
                    (categoria or "seguimiento")[:100],
                    str(contenido or "").strip(),
                    (tipo_fuente or "auditoria")[:60],
                    json.dumps(referencia_fuente or {}, ensure_ascii=False),
                    imp,
                ),
            ).fetchone()
            return str(fila["id"])

    def buscar_antecedentes_documento(
        self,
        nombre_archivo: str,
        hash_sha256: Optional[str] = None,
        texto_extraido: str = "",
        limite: int = 3,
    ) -> dict:
        """
        Detecta si un documento ya fue revisado antes (mismo SHA-256) o si es una
        version actualizada / complemento de uno previo (por nombre o palabras clave).
        Tambien recupera acuerdos en memoria_contextual y mensajes previos ligados.
        """
        coincidencia_exacta: Optional[dict] = None
        relacionados: list[dict] = []
        auditoria_ids: list[str] = []

        with self._db.transaccion_autenticada(self._contexto) as conn:
            # 1) Coincidencia exacta por huella SHA-256
            if hash_sha256:
                fila_exacta = conn.execute(
                    """
                    SELECT
                        d.id AS documento_id,
                        d.nombre_archivo,
                        d.fecha_creacion AS fecha_documento,
                        a.id AS auditoria_id,
                        a.modo,
                        a.nivel_riesgo,
                        a.resumen_ejecutivo,
                        a.analisis_completo,
                        a.fecha_creacion AS fecha_auditoria
                    FROM nexluk.documentos d
                    JOIN nexluk.auditorias a ON a.id = d.auditoria_id
                    WHERE TRIM(d.hash_sha256) = %s
                    ORDER BY d.fecha_creacion DESC
                    LIMIT 1
                    """,
                    (hash_sha256.strip(),),
                ).fetchone()

                if fila_exacta:
                    aud_id = str(fila_exacta["auditoria_id"])
                    auditoria_ids.append(aud_id)
                    coincidencia_exacta = {
                        "documento_id": str(fila_exacta["documento_id"]),
                        "auditoria_id": aud_id,
                        "nombre_archivo": fila_exacta["nombre_archivo"],
                        "fecha": _formatear_fecha(fila_exacta["fecha_auditoria"]),
                        "modo": fila_exacta["modo"],
                        "nivel_riesgo": fila_exacta["nivel_riesgo"],
                        "resumen": fila_exacta["resumen_ejecutivo"] or (fila_exacta["analisis_completo"] or "")[:1200],
                    }

            # 2) Versiones actualizadas / documentos relacionados por nombre o texto
            stem = os.path.splitext(nombre_archivo or "")[0]
            terminos = _extraer_terminos(stem, max_terminos=4)
            if len(terminos) < 4 and texto_extraido:
                for t in _extraer_terminos(texto_extraido[:1500], max_terminos=4):
                    if t not in terminos:
                        terminos.append(t)
                    if len(terminos) >= 6:
                        break

            if terminos:
                condiciones = []
                params: list[Any] = []
                for t in terminos:
                    patron = f"%{t}%"
                    condiciones.append(
                        "(d.nombre_archivo ILIKE %s OR a.archivo_principal ILIKE %s OR COALESCE(d.texto_extraido, '') ILIKE %s)"
                    )
                    params.extend([patron, patron, patron])

                where_rel = " OR ".join(condiciones)
                filas_rel = conn.execute(
                    f"""
                    SELECT DISTINCT ON (a.id)
                        d.id AS documento_id,
                        d.nombre_archivo,
                        a.id AS auditoria_id,
                        a.archivo_principal,
                        a.modo,
                        a.nivel_riesgo,
                        a.resumen_ejecutivo,
                        a.analisis_completo,
                        a.fecha_creacion AS fecha_auditoria
                    FROM nexluk.auditorias a
                    LEFT JOIN nexluk.documentos d ON d.auditoria_id = a.id
                    WHERE {where_rel}
                    ORDER BY a.id, a.fecha_creacion DESC
                    LIMIT %s
                    """,
                    params + [int(limite) + 1],
                ).fetchall()

                for r in filas_rel:
                    aud_id = str(r["auditoria_id"])
                    if aud_id in auditoria_ids:
                        continue
                    auditoria_ids.append(aud_id)
                    relacionados.append(
                        {
                            "documento_id": str(r["documento_id"]) if r["documento_id"] else None,
                            "auditoria_id": aud_id,
                            "nombre_archivo": r["nombre_archivo"] or r["archivo_principal"],
                            "fecha": _formatear_fecha(r["fecha_auditoria"]),
                            "modo": r["modo"],
                            "nivel_riesgo": r["nivel_riesgo"],
                            "resumen": r["resumen_ejecutivo"] or (r["analisis_completo"] or "")[:1000],
                        }
                    )
                    if len(relacionados) >= limite:
                        break

            # 3) Memorias (acuerdos/pendientes) y mensajes previos de esas auditorias
            memorias: list[dict] = []
            mensajes_previos: list[dict] = []
            if auditoria_ids:
                filas_mem = conn.execute(
                    """
                    SELECT categoria, contenido, importancia, fecha_creacion
                    FROM nexluk.memoria_contextual
                    WHERE activa = true AND auditoria_id = ANY(%s::uuid[])
                    ORDER BY importancia DESC, fecha_creacion DESC
                    LIMIT 8
                    """,
                    (auditoria_ids,),
                ).fetchall()
                memorias = [
                    {
                        "categoria": m["categoria"],
                        "contenido": m["contenido"],
                        "importancia": m["importancia"],
                        "fecha": _formatear_fecha(m["fecha_creacion"]),
                    }
                    for m in filas_mem
                ]

                filas_msg = conn.execute(
                    """
                    SELECT m.rol, m.contenido, m.fecha_creacion, c.titulo
                    FROM nexluk.mensajes m
                    JOIN nexluk.conversaciones c ON c.id = m.conversacion_id
                    WHERE c.auditoria_id = ANY(%s::uuid[])
                    ORDER BY m.fecha_creacion DESC
                    LIMIT 6
                    """,
                    (auditoria_ids,),
                ).fetchall()
                mensajes_previos = [
                    {
                        "rol": msg["rol"],
                        "contenido": msg["contenido"][:600],
                        "conversacion": msg["titulo"],
                        "fecha": _formatear_fecha(msg["fecha_creacion"]),
                    }
                    for msg in reversed(filas_msg)
                ]

        return {
            "coincidencia_exacta": coincidencia_exacta,
            "relacionados": relacionados,
            "memorias": memorias,
            "mensajes_previos": mensajes_previos,
        }

    def buscar_en_memoria_global(
        self,
        consulta: str,
        limite_auditorias: int = 4,
        limite_memorias: int = 6,
        limite_mensajes: int = 6,
    ) -> dict:
        """
        Busca en auditorias, documentos, memoria_contextual y mensajes del usuario
        para responder consultas de recuerdo sin necesidad de subir archivos.
        """
        terminos = _extraer_terminos(consulta, max_terminos=6)

        with self._db.transaccion_autenticada(self._contexto) as conn:
            if terminos:
                cond_aud = " OR ".join(
                    [
                        "(a.archivo_principal ILIKE %s OR COALESCE(a.resumen_ejecutivo, '') ILIKE %s "
                        "OR COALESCE(a.analisis_completo, '') ILIKE %s OR COALESCE(d.texto_extraido, '') ILIKE %s)"
                        for _ in terminos
                    ]
                )
                params_aud: list[Any] = []
                for t in terminos:
                    p = f"%{t}%"
                    params_aud.extend([p, p, p, p])

                filas_aud = conn.execute(
                    f"""
                    SELECT DISTINCT ON (a.id)
                        a.id,
                        a.archivo_principal,
                        a.modo,
                        a.nivel_riesgo,
                        a.resumen_ejecutivo,
                        a.analisis_completo,
                        a.fecha_creacion,
                        d.nombre_archivo
                    FROM nexluk.auditorias a
                    LEFT JOIN nexluk.documentos d ON d.auditoria_id = a.id
                    WHERE {cond_aud}
                    ORDER BY a.id, a.fecha_creacion DESC
                    LIMIT %s
                    """,
                    params_aud + [int(limite_auditorias)],
                ).fetchall()

                cond_mem = " OR ".join(["(contenido ILIKE %s OR categoria ILIKE %s)" for _ in terminos])
                params_mem: list[Any] = []
                for t in terminos:
                    p = f"%{t}%"
                    params_mem.extend([p, p])

                filas_mem = conn.execute(
                    f"""
                    SELECT categoria, contenido, importancia, referencia_fuente, fecha_creacion
                    FROM nexluk.memoria_contextual
                    WHERE activa = true AND ({cond_mem})
                    ORDER BY importancia DESC, fecha_creacion DESC
                    LIMIT %s
                    """,
                    params_mem + [int(limite_memorias)],
                ).fetchall()

                cond_msg = " OR ".join(["m.contenido ILIKE %s" for _ in terminos])
                params_msg = [f"%{t}%" for t in terminos]

                filas_msg = conn.execute(
                    f"""
                    SELECT m.rol, m.contenido, m.fecha_creacion, c.titulo
                    FROM nexluk.mensajes m
                    JOIN nexluk.conversaciones c ON c.id = m.conversacion_id
                    WHERE {cond_msg}
                    ORDER BY m.fecha_creacion DESC
                    LIMIT %s
                    """,
                    params_msg + [int(limite_mensajes)],
                ).fetchall()
            else:
                filas_aud = []
                filas_mem = []
                filas_msg = []

            # Respaldo reciente si la pregunta es abierta (ej. "que hemos revisado")
            if not filas_aud:
                filas_aud = conn.execute(
                    """
                    SELECT
                        a.id,
                        a.archivo_principal,
                        a.modo,
                        a.nivel_riesgo,
                        a.resumen_ejecutivo,
                        a.analisis_completo,
                        a.fecha_creacion,
                        NULL::varchar AS nombre_archivo
                    FROM nexluk.auditorias a
                    ORDER BY a.fecha_creacion DESC
                    LIMIT %s
                    """,
                    (int(limite_auditorias),),
                ).fetchall()

            if not filas_mem:
                filas_mem = conn.execute(
                    """
                    SELECT categoria, contenido, importancia, referencia_fuente, fecha_creacion
                    FROM nexluk.memoria_contextual
                    WHERE activa = true
                    ORDER BY importancia DESC, fecha_creacion DESC
                    LIMIT %s
                    """,
                    (int(limite_memorias),),
                ).fetchall()

        return {
            "auditorias": [
                {
                    "auditoria_id": str(r["id"]),
                    "archivo": r["nombre_archivo"] or r["archivo_principal"],
                    "fecha": _formatear_fecha(r["fecha_creacion"]),
                    "modo": r["modo"],
                    "nivel_riesgo": r["nivel_riesgo"],
                    "extracto": r["resumen_ejecutivo"] or (r["analisis_completo"] or "")[:1200],
                }
                for r in filas_aud
            ],
            "memorias": [
                {
                    "categoria": m["categoria"],
                    "contenido": m["contenido"],
                    "importancia": m["importancia"],
                    "referencia": m["referencia_fuente"],
                    "fecha": _formatear_fecha(m["fecha_creacion"]),
                }
                for m in filas_mem
            ],
            "mensajes": [
                {
                    "rol": msg["rol"],
                    "contenido": msg["contenido"][:600],
                    "conversacion": msg["titulo"],
                    "fecha": _formatear_fecha(msg["fecha_creacion"]),
                }
                for msg in filas_msg
            ],
        }