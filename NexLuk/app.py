import streamlit as st
import traceback
import io
import re
import html
import edge_tts
import asyncio
import os

# Modulos de la arquitectura modular
from utilidades import obtener_texto_documento, construir_expediente, generar_voz_neuronal
from lector import Lector
from escudo import Escudo
from redactor import Redactor
from formateador import Formateador
from prompts import GestorPrompts
from inteligencia import MotorIA
from boveda_neon import BovedaNeon, calcular_sha256
from auth_ui import requerir_autenticacion, renderizar_panel_usuario_sidebar
from estilos import aplicar_estilos
from interfaz import dibujar_sidebar

# Configuracion de pagina y sistema de diseno
aplicar_estilos()

# Inicializacion de Session State
if "reporte_actual" not in st.session_state:
    st.session_state.reporte_actual = None
if "documento_cargado" not in st.session_state:
    st.session_state.documento_cargado = None
if "documentos_cargados" not in st.session_state:
    st.session_state.documentos_cargados = []
if "datos_escudo" not in st.session_state:
    st.session_state.datos_escudo = None
if "datos_escudo_expediente" not in st.session_state:
    st.session_state.datos_escudo_expediente = None
if "historial_chat" not in st.session_state:
    st.session_state.historial_chat = []
if "modo_auditoria" not in st.session_state:
    st.session_state.modo_auditoria = "Auditoria individual"
if "mostrar_asistente" not in st.session_state:
    st.session_state.mostrar_asistente = False
if "ultimo_audio" not in st.session_state:
    st.session_state.ultimo_audio = None
if "conversacion_id" not in st.session_state:
    st.session_state.conversacion_id = None
if "auditoria_actual_id" not in st.session_state:
    st.session_state.auditoria_actual_id = None

# Bloqueo de autenticacion contra Neon (detiene la app si no hay sesion valida)
contexto_usuario = requerir_autenticacion()

_PALABRAS_ACUERDO = (
    "acuerdo", "acordamos", "quedamos", "pendiente", "falta", "faltan",
    "traer", "firmas", "firma", "voucher", "comprobante", "entregar",
    "enviar", "corregir", "subsanar", "recuerda", "recordar", "seguimiento",
)


def _es_nota_de_acuerdo(texto: str) -> bool:
    t = (texto or "").lower()
    return any(palabra in t for palabra in _PALABRAS_ACUERDO)


def _resumir_texto(texto: str, max_len: int = 800) -> str:
    limpio = re.sub(r"\s+", " ", str(texto or "")).strip()
    return limpio[:max_len]


def calcular_kpis_reales(archivos_subidos):
    reporte = st.session_state.reporte_actual
    if isinstance(reporte, list) and len(reporte) > 0:
        docs_proc = len(reporte)
        total_ips = sum(len(r.get("datos_escudo", {}).get("ips", [])) for r in reporte)
        total_urls = sum(len(r.get("datos_escudo", {}).get("enlaces", [])) for r in reporte)
        estados = [r.get("datos_escudo", {}).get("estado_seguridad", "verde") for r in reporte]
        if "rojo" in estados:
            estado_txt, estado_color = "Alerta Critica", "#EF4444"
        elif "amarillo" in estados:
            estado_txt, estado_color = "Revision Requerida", "#F59E0B"
        else:
            estado_txt, estado_color = "Normal", "#21C995"
        return docs_proc, "Procesados", estado_txt, estado_color, total_ips, total_urls

    if reporte is not None:
        docs_proc = len(st.session_state.documentos_cargados) or (len(archivos_subidos) if archivos_subidos else 1)
        datos = st.session_state.datos_escudo or {}
        total_ips = len(datos.get("ips", []))
        total_urls = len(datos.get("enlaces", []))
        est = datos.get("estado_seguridad", "verde")
        if est == "rojo":
            estado_txt, estado_color = "Alerta Critica", "#EF4444"
        elif est == "amarillo":
            estado_txt, estado_color = "Revision Requerida", "#F59E0B"
        else:
            estado_txt, estado_color = "Normal", "#21C995"
        return docs_proc, "En expediente", estado_txt, estado_color, total_ips, total_urls

    docs_cargados = len(archivos_subidos) if archivos_subidos else 0
    return docs_cargados, "Cargados (en espera)", "En espera", "#929BB2", 0, 0


def mostrar_alertas_phishing(datos):
    alertas = datos.get("alertas_phishing", [])
    if not alertas:
        return

    estado = datos.get("estado_seguridad", "amarillo")
    borde = "#EF4444" if estado == "rojo" else "#F59E0B"
    fondo = "rgba(239, 68, 68, 0.08)" if estado == "rojo" else "rgba(245, 158, 11, 0.08)"
    titulo_color = "#F87171" if estado == "rojo" else "#FBBF24"
    etiqueta = "ALERTA CRITICA DE PHISHING" if estado == "rojo" else "ADVERTENCIA: ENLACES SOSPECHOSOS"

    items_html = ""
    for item in alertas:
        url = html.escape(str(item.get("url", "URL desconocida")))
        indicadores = html.escape(", ".join(item.get("indicadores", [])) or "patron_sospechoso")
        items_html += (
            f'<div style="margin-top:8px; padding:10px 12px; background:#0B0D17; '
            f'border:1px solid rgba(146,155,178,0.14); border-radius:8px;">'
            f'<div style="color:#F3F5FC; font-size:0.83rem; word-break:break-all;"><strong>URL:</strong> {url}</div>'
            f'<div style="color:#929BB2; font-size:0.74rem; margin-top:4px;">'
            f'<strong>Indicadores:</strong> <span style="color:{titulo_color};">{indicadores}</span></div>'
            f'</div>'
        )

    st.markdown(
        f"""
        <div style="background:{fondo}; border:1px solid rgba(146,155,178,0.14); border-left:4px solid {borde};
                    border-radius:10px; padding:14px 16px; margin:12px 0;">
            <div style="color:{titulo_color}; font-size:0.80rem; font-weight:700; letter-spacing:0.06em;">
                {etiqueta} ({len(alertas)} detectado(s))
            </div>
            <div style="color:#929BB2; font-size:0.80rem; margin-top:4px;">
                El analisis estatico detecto enlaces con patrones asociados a riesgo o suplantacion:
            </div>
            {items_html}
        </div>
        """,
        unsafe_allow_html=True
    )


def renderizar_entidades(datos):
    mostrar_alertas_phishing(datos)
    ips = datos.get("ips", [])
    enlaces = datos.get("enlaces", [])
    correos = datos.get("correos", [])

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Direcciones IP**")
        if ips:
            for item in ips:
                st.caption(f"{item.get('ip')} - {item.get('tipo')}")
        else:
            st.caption("Sin IPs detectadas.")
    with c2:
        st.markdown("**URLs Analizadas**")
        if enlaces:
            for item in enlaces:
                marca = "Sospechoso" if item.get("sospechoso") else "Normal"
                st.caption(f"[{marca}] {item.get('url')}")
        else:
            st.caption("Sin URLs detectadas.")
    with c3:
        st.markdown("**Correos Detectados**")
        if correos:
            for correo in correos:
                st.caption(correo)
        else:
            st.caption("Sin correos detectados.")


def renderizar_panel_asistente(api_key, modo_seleccionado, contexto_usuario):
    st.markdown(
        """
        <div class="nl-assistant-header">
            <div class="nl-assistant-brand">
                <div class="nl-assistant-avatar">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                        <path d="M12 3L14.5 9.5L21 12L14.5 14.5L12 21L9.5 14.5L3 12L9.5 9.5L12 3Z" fill="#FFFFFF"/>
                    </svg>
                </div>
                <div>
                    <div class="nl-assistant-name">NexLuk Assistant</div>
                    <div class="nl-assistant-sub">Consulta activa y memoria historica en Neon</div>
                </div>
            </div>
            <div class="nl-status-pill"><span class="nl-status-dot"></span>Con memoria</div>
        </div>
        """,
        unsafe_allow_html=True
    )

    with st.container(height=420, border=True):
        if not st.session_state.historial_chat:
            st.markdown(
                """
                <div style="text-align:center; padding:44px 16px; color:#929BB2; font-size:0.84rem;">
                    Pregunta sobre la auditoria actual o consulta tu memoria en Neon sin subir archivos.<br>
                    Ejemplo: <em>"¿Te acuerdas que faltaba en el formato de residencia?"</em>
                </div>
                """,
                unsafe_allow_html=True
            )
        else:
            for mensaje in st.session_state.historial_chat:
                contenido_seguro = html.escape(str(mensaje["contenido"])).replace("\n", "<br>")
                if mensaje["rol"] == "user":
                    st.markdown(
                        f"""
                        <div class="nl-msg-row-user">
                            <div class="nl-bubble-user">
                                <div class="nl-msg-meta" style="color:rgba(255,255,255,0.75); text-align:right;">Tu</div>
                                {contenido_seguro}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                else:
                    st.markdown(
                        f"""
                        <div class="nl-msg-row-ai">
                            <div class="nl-bubble-ai">
                                <div class="nl-msg-meta">NexLuk Assistant</div>
                                {contenido_seguro}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

    if st.session_state.ultimo_audio and os.path.exists(st.session_state.ultimo_audio):
        st.audio(st.session_state.ultimo_audio, format="audio/mp3")

    with st.form("form_nexluk_assistant", clear_on_submit=True):
        col_inp, col_btn = st.columns([4, 1])
        with col_inp:
            pregunta_usuario = st.text_input(
                "Consulta",
                placeholder="Pregunta sobre esta auditoria o recuerda documentos pasados...",
                label_visibility="collapsed"
            )
        with col_btn:
            enviar = st.form_submit_button("Enviar", type="primary", use_container_width=True)

    if enviar and pregunta_usuario.strip():
        texto_pregunta = pregunta_usuario.strip()
        if not api_key:
            st.error("Conexion rechazada: Ingresa la API Key en el panel lateral.")
        else:
            st.session_state.historial_chat.append({"rol": "user", "contenido": texto_pregunta})
            with st.spinner("Consultando memoria en Neon y sintetizando respuesta..."):
                try:
                    boveda = BovedaNeon(contexto_usuario)

                    # 1. Buscar en la memoria historica del usuario (RLS)
                    memoria_global = None
                    try:
                        memoria_global = boveda.buscar_en_memoria_global(texto_pregunta)
                    except Exception:
                        memoria_global = None

                    # 2. Persistir conversacion y mensaje del usuario en Neon
                    try:
                        if not st.session_state.conversacion_id:
                            titulo_conv = texto_pregunta[:80]
                            st.session_state.conversacion_id = boveda.crear_conversacion(
                                titulo=titulo_conv,
                                auditoria_id=st.session_state.auditoria_actual_id
                            )
                        boveda.guardar_mensaje(
                            st.session_state.conversacion_id,
                            "usuario",
                            texto_pregunta
                        )
                        if _es_nota_de_acuerdo(texto_pregunta):
                            boveda.guardar_memoria(
                                categoria="acuerdo_chat",
                                contenido=texto_pregunta,
                                auditoria_id=st.session_state.auditoria_actual_id,
                                conversacion_id=st.session_state.conversacion_id,
                                tipo_fuente="chat_usuario",
                                referencia_fuente={"origen": "NexLuk Assistant"},
                                importancia=4
                            )
                    except Exception as error_mem:
                        st.warning(f"No se pudo guardar el mensaje en Neon: {error_mem}")

                    # 3. Contexto de la auditoria activa (si existe)
                    contexto = st.session_state.reporte_actual
                    if isinstance(contexto, list):
                        contexto_chat = ""
                        for resultado in contexto:
                            contexto_chat += f"\n\nDOCUMENTO: {resultado['nombre']}\n\n{resultado['reporte']}"
                    elif contexto:
                        contexto_chat = contexto
                    else:
                        contexto_chat = ""

                    gestor_chat = GestorPrompts()
                    prompt_chat = gestor_chat.obtener_prompt_chat(
                        rol=modo_seleccionado,
                        contexto_auditoria=contexto_chat,
                        pregunta_usuario=texto_pregunta,
                        memoria_global=memoria_global
                    )

                    motor_chat = MotorIA(api_key=api_key)
                    respuesta_chat = motor_chat.consultar(
                        prompt_chat,
                        documento=st.session_state.documento_cargado
                    )

                    formateador_chat = Formateador()
                    respuesta_limpia = formateador_chat.limpiar_texto(respuesta_chat)

                    st.session_state.historial_chat.append({
                        "rol": "assistant",
                        "contenido": respuesta_limpia
                    })

                    # 4. Guardar respuesta del asistente en Neon
                    try:
                        if st.session_state.conversacion_id:
                            boveda.guardar_mensaje(
                                st.session_state.conversacion_id,
                                "assistant",
                                respuesta_limpia
                            )
                    except Exception:
                        pass

                    texto_voz = respuesta_limpia
                    texto_voz = re.sub(r'\((.*?)\)', r'entre parentesis \1', texto_voz)
                    texto_voz = texto_voz.replace("*", "").replace("#", "").replace('"', "")
                    texto_voz = re.sub(r'^\s*-\s+', '', texto_voz, flags=re.MULTILINE)

                    try:
                        archivo_audio = "respuesta_nexus.mp3"
                        asyncio.run(generar_voz_neuronal(texto_voz, archivo_audio))
                        st.session_state.ultimo_audio = archivo_audio
                    except Exception as error_voz:
                        st.warning(f"No se pudo generar el audio: {error_voz}")

                    st.rerun()

                except Exception as e:
                    st.error(f"Error de comunicacion: {str(e)}")


def renderizar_historial_boveda(contexto_usuario):
    col_titulo, col_btn = st.columns([4, 1])
    with col_titulo:
        st.markdown('<div class="nl-section-heading">Historial de Auditorias en Neon</div>', unsafe_allow_html=True)
    with col_btn:
        st.button("Actualizar", key="btn_actualizar_historial", use_container_width=True)

    try:
        boveda = BovedaNeon(contexto_usuario)
        registros = boveda.obtener_historial()
    except Exception as error_hist:
        st.error(f"No se pudo consultar el historial en Neon: {str(error_hist)}")
        return

    if not registros:
        st.markdown(
            """
            <div style="background:#121625; border:1px dashed rgba(146,155,178,0.22); border-radius:14px;
                        padding:36px 24px; text-align:center; margin-top:10px;">
                <div style="color:#F3F5FC; font-size:1.00rem; font-weight:600;">
                    Sin auditorias registradas todavia
                </div>
                <div style="color:#929BB2; font-size:0.84rem; margin-top:6px;">
                    Cuando ejecutes un analisis, quedara guardado automaticamente en tu boveda de Neon.
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )
        return

    filtro = st.text_input(
        "Filtrar historial",
        placeholder="Buscar por archivo, modo o nivel de riesgo...",
        key="filtro_historial_neon"
    ).strip().lower()

    filas = []
    for aud_id, fecha, archivo, modo, nivel_riesgo in registros:
        texto_busqueda = f"{archivo} {modo} {nivel_riesgo} {fecha}".lower()
        if filtro and filtro not in texto_busqueda:
            continue
        filas.append({
            "Fecha": fecha,
            "Archivo / Expediente": archivo,
            "Modo": str(modo).capitalize(),
            "Nivel de Riesgo": nivel_riesgo,
            "ID": str(aud_id)[:8]
        })

    st.caption(f"Mostrando {len(filas)} de {len(registros)} auditoria(s) visibles para {contexto_usuario.username}.")

    if filas:
        st.dataframe(filas, use_container_width=True, hide_index=True)
    else:
        st.info("No hay registros que coincidan con el filtro aplicado.")


# Renderizamos la barra lateral y el control de sesion
api_key, modo_seleccionado, archivos_subidos, modo_auditoria, ejecutar = dibujar_sidebar()
renderizar_panel_usuario_sidebar(contexto_usuario)

# 1. BARRA SUPERIOR DE IDENTIDAD
seccion_actual = "Resultados de Auditoria" if st.session_state.reporte_actual else "Workspace Principal"
st.markdown(
    f"""
    <div class="nl-topbar">
        <div class="nl-topbar-left">
            <div class="nl-logo-box">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
                    <path d="M12 2L20 7V17L12 22L4 17V7L12 2Z" stroke="#536DFF" stroke-width="2"/>
                    <path d="M12 6.5L16.5 9.2V14.8L12 17.5L7.5 14.8V9.2L12 6.5Z" fill="#8875FF"/>
                </svg>
            </div>
            <div>
                <div class="nl-title-row">
                    <span class="nl-main-title">NexLuk Core</span>
                    <span class="nl-version-badge">CORE 2.0</span>
                </div>
                <div class="nl-subtitle">Intelligent Document Analysis &amp; Hybrid Assistance</div>
            </div>
        </div>
        <div class="nl-topbar-right">
            <span class="nl-section-pill">{seccion_actual}</span>
            <span class="nl-section-pill">Directiva: {modo_seleccionado.capitalize()}</span>
            <span class="nl-status-pill"><span class="nl-status-dot"></span>Sistema en linea</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# 2. ZONA DE BIENVENIDA
st.markdown(
    """
    <div class="nl-welcome">
        <div>
            <div class="nl-welcome-title">Bienvenido a NexLuk Core</div>
            <div class="nl-welcome-desc">Tu entorno inteligente para el analisis y procesamiento documental.</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# EJECUCION DEL ANALISIS
if ejecutar:
    if not api_key:
        st.error("Solicitud detenida: Se requiere la Credencial API en el panel lateral.")
    elif not archivos_subidos:
        st.warning("Protocolo en espera: Debes cargar al menos un documento.")
    else:
        try:
            lector = Lector()
            documentos = []

            with st.spinner("Leyendo y normalizando documentos..."):
                for archivo in archivos_subidos:
                    try:
                        raw_bytes = archivo.getvalue()
                        documento = lector.leer_archivo(archivo)
                        documento["_tamano_bytes"] = len(raw_bytes)
                        documento["_hash_sha256"] = calcular_sha256(raw_bytes)
                        documento["_mime"] = getattr(archivo, "type", "") or documento.get("mime", "")
                        documentos.append(documento)
                    except Exception as error_archivo:
                        st.error(f"No se pudo leer {archivo.name}: {str(error_archivo)}")

            if not documentos:
                st.error("No fue posible leer ninguno de los documentos.")
                st.stop()

            st.session_state.documentos_cargados = documentos
            boveda = BovedaNeon(contexto_usuario)

            if modo_auditoria == "Auditoria individual":
                reportes = []
                escudo = Escudo()
                gestor_prompts = GestorPrompts()
                motor_ia = MotorIA(api_key=api_key)
                formateador = Formateador()
                progreso = st.progress(0)
                estado_texto = st.empty()
                total = len(documentos)
                ultimo_id_audit = None

                for indice, documento in enumerate(documentos, start=1):
                    nombre = documento.get("nombre", f"Documento_{indice}")
                    estado_texto.info(f"Procesando documento {indice} de {total}: {nombre}")

                    texto_documento = obtener_texto_documento(documento)
                    datos_escudo = escudo.escanear_documento(texto_documento)
                    hash_doc = documento.get("_hash_sha256") or calcular_sha256(texto_documento)

                    # Buscar antecedentes previos (exactos o versiones relacionadas) en Neon
                    antecedentes = None
                    try:
                        antecedentes = boveda.buscar_antecedentes_documento(
                            nombre_archivo=nombre,
                            hash_sha256=hash_doc,
                            texto_extraido=texto_documento
                        )
                    except Exception:
                        antecedentes = None

                    prompt_instruccion = gestor_prompts.obtener_prompt(
                        rol=modo_seleccionado,
                        instruccion_usuario=f"Analiza el documento '{nombre}' bajo el enfoque de {modo_seleccionado}.",
                        antecedentes=antecedentes
                    )

                    respuesta_ia = motor_ia.consultar(prompt_instruccion, documento=documento)
                    reporte_limpio = formateador.limpiar_texto(respuesta_ia)

                    tiene_ant = bool(
                        antecedentes
                        and (antecedentes.get("coincidencia_exacta") or antecedentes.get("relacionados"))
                    )
                    reportes.append({
                        "nombre": nombre,
                        "reporte": reporte_limpio,
                        "datos_escudo": datos_escudo,
                        "tiene_antecedentes": tiene_ant
                    })

                    try:
                        id_audit = boveda.guardar_registro(
                            archivo=nombre,
                            modo=modo_seleccionado,
                            analisis_completo=reporte_limpio,
                            resumen_ejecutivo=_resumir_texto(reporte_limpio)
                        )
                        boveda.guardar_documento(
                            auditoria_id=id_audit,
                            nombre_archivo=nombre,
                            extension=documento.get("extension", ""),
                            tipo_mime=documento.get("_mime", ""),
                            tamano_bytes=documento.get("_tamano_bytes", len(texto_documento)),
                            hash_sha256=hash_doc,
                            texto_extraido=texto_documento
                        )
                        boveda.guardar_entidades(id_audit, datos_escudo)
                        ultimo_id_audit = id_audit
                    except Exception as error_boveda:
                        st.warning(f"No se pudo guardar {nombre} en la boveda: {str(error_boveda)}")

                    progreso.progress(indice / total)

                estado_texto.empty()
                st.session_state.reporte_actual = reportes
                st.session_state.documento_cargado = documentos[0]
                st.session_state.datos_escudo = reportes[0]["datos_escudo"]
                st.session_state.auditoria_actual_id = ultimo_id_audit
                st.session_state.conversacion_id = None
                st.success(f"Auditoria finalizada: {len(reportes)} documento(s) analizado(s).")

            else:
                with st.spinner("Construyendo expediente documental..."):
                    contenido_expediente = construir_expediente(documentos)
                    documento_expediente = {
                        "nombre": f"Expediente_{len(documentos)}_documentos",
                        "extension": "txt",
                        "tipo": "texto",
                        "contenido": contenido_expediente,
                        "mime": "text/plain"
                    }

                escudo = Escudo()
                datos_escudo = escudo.escanear_documento(contenido_expediente)
                st.session_state.datos_escudo_expediente = datos_escudo

                nombres = ", ".join(d.get("nombre", "Sin nombre") for d in documentos)
                antecedentes = None
                try:
                    antecedentes = boveda.buscar_antecedentes_documento(
                        nombre_archivo=nombres,
                        hash_sha256=calcular_sha256(contenido_expediente),
                        texto_extraido=contenido_expediente
                    )
                except Exception:
                    antecedentes = None

                gestor_prompts = GestorPrompts()
                prompt_instruccion = gestor_prompts.obtener_prompt(
                    rol=modo_seleccionado,
                    instruccion_usuario=(
                        "Realiza una auditoria integral del expediente completo. "
                        "Analiza todos los documentos en conjunto y detecta relaciones, "
                        "contradicciones y riesgos. Aqui esta el contenido exacto del expediente "
                        f"para analizar:\n\n{contenido_expediente}"
                    ),
                    antecedentes=antecedentes
                )

                with st.spinner("Ejecutando analisis integral con IA..."):
                    motor_ia = MotorIA(api_key=api_key)
                    respuesta_ia = motor_ia.consultar(prompt_instruccion, documento=documento_expediente)

                formateador = Formateador()
                reporte_limpio = formateador.limpiar_texto(respuesta_ia)

                st.session_state.reporte_actual = reporte_limpio
                st.session_state.documento_cargado = documento_expediente
                st.session_state.datos_escudo = datos_escudo

                try:
                    id_audit = boveda.guardar_registro(
                        archivo=f"EXPEDIENTE: {nombres}",
                        modo=modo_seleccionado,
                        analisis_completo=reporte_limpio,
                        resumen_ejecutivo=_resumir_texto(reporte_limpio)
                    )
                    for doc in documentos:
                        texto_doc = obtener_texto_documento(doc)
                        boveda.guardar_documento(
                            auditoria_id=id_audit,
                            nombre_archivo=doc.get("nombre", "Sin nombre"),
                            extension=doc.get("extension", ""),
                            tipo_mime=doc.get("_mime", ""),
                            tamano_bytes=doc.get("_tamano_bytes", len(texto_doc)),
                            hash_sha256=doc.get("_hash_sha256") or calcular_sha256(texto_doc),
                            texto_extraido=texto_doc
                        )
                    boveda.guardar_entidades(id_audit, datos_escudo)
                    st.session_state.auditoria_actual_id = id_audit
                    st.session_state.conversacion_id = None
                except Exception as error_boveda:
                    st.warning(f"El analisis termino, pero no fue posible guardar: {str(error_boveda)}")

                st.success("Auditoria del expediente finalizada.")

        except Exception as e:
            st.error(f"Falla en el sistema: {str(e)}")
            st.text(traceback.format_exc())

# 3. PANEL DE RESUMEN (KPIs REALES)
docs_num, docs_sub, estado_txt, estado_color, total_ips, total_urls = calcular_kpis_reales(archivos_subidos)
st.markdown(
    f"""
    <div class="nl-kpi-grid">
        <div class="nl-kpi-card">
            <div class="nl-kpi-top">
                <span class="nl-kpi-label">Documentos</span>
                <div class="nl-kpi-icon">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#536DFF" stroke-width="2">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                        <polyline points="14 2 14 8 20 8"/>
                    </svg>
                </div>
            </div>
            <div class="nl-kpi-value">{docs_num} / 6</div>
            <div class="nl-kpi-sub">{docs_sub}</div>
        </div>
        <div class="nl-kpi-card">
            <div class="nl-kpi-top">
                <span class="nl-kpi-label">Estado de Auditoria</span>
                <div class="nl-kpi-icon">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="{estado_color}" stroke-width="2">
                        <circle cx="12" cy="12" r="10"/>
                        <path d="M9 12l2 2 4-4"/>
                    </svg>
                </div>
            </div>
            <div class="nl-kpi-value" style="color:{estado_color}; font-size:1.25rem;">{estado_txt}</div>
            <div class="nl-kpi-sub">Modo: {modo_auditoria}</div>
        </div>
        <div class="nl-kpi-card">
            <div class="nl-kpi-top">
                <span class="nl-kpi-label">IPs Detectadas</span>
                <div class="nl-kpi-icon">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#8875FF" stroke-width="2">
                        <rect x="2" y="3" width="20" height="14" rx="2"/>
                        <line x1="8" y1="21" x2="16" y2="21"/>
                        <line x1="12" y1="17" x2="12" y2="21"/>
                    </svg>
                </div>
            </div>
            <div class="nl-kpi-value">{total_ips}</div>
            <div class="nl-kpi-sub">Analisis estatico local</div>
        </div>
        <div class="nl-kpi-card">
            <div class="nl-kpi-top">
                <span class="nl-kpi-label">URLs Detectadas</span>
                <div class="nl-kpi-icon">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#536DFF" stroke-width="2">
                        <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/>
                        <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>
                    </svg>
                </div>
            </div>
            <div class="nl-kpi-value">{total_urls}</div>
            <div class="nl-kpi-sub">Verificacion de enlaces</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# 4, 5 y 6. WORKSPACE ADAPTABLE + NEXLUK ASSISTANT (SIEMPRE DISPONIBLE) + HISTORIAL EN NEON
tab_auditoria, tab_historial = st.tabs(["Auditoria Activa", "Historial en Neon"])

with tab_auditoria:
    col_head, col_toggle = st.columns([4, 1.3])
    with col_head:
        titulo_panel = "Panel de Resultados y Reportes" if st.session_state.reporte_actual else "Workspace y Memoria Conversacional"
        st.markdown(f'<div class="nl-section-heading">{titulo_panel}</div>', unsafe_allow_html=True)
    with col_toggle:
        st.session_state.mostrar_asistente = st.toggle(
            "NexLuk Assistant",
            value=st.session_state.mostrar_asistente,
            help="Abre el asistente para consultar la auditoria actual o recordar documentos y acuerdos previos."
        )

    if st.session_state.mostrar_asistente:
        col_workspace, col_assistant = st.columns([1.85, 1], gap="large")
    else:
        col_workspace = st.container()
        col_assistant = None

    with col_workspace:
        if st.session_state.reporte_actual:
            if isinstance(st.session_state.reporte_actual, list):
                for indice, resultado in enumerate(st.session_state.reporte_actual, start=1):
                    nombre = resultado.get("nombre", f"Documento {indice}")
                    ext = os.path.splitext(nombre)[1].replace(".", "").upper() or "DOC"
                    reporte = resultado.get("reporte", "")
                    datos = resultado.get("datos_escudo", {})
                    seguridad = datos.get("estado_seguridad", "verde")
                    badge_mem = '<span class="nl-badge nl-badge-blue">Seguimiento Neon</span>' if resultado.get("tiene_antecedentes") else ""

                    if seguridad == "rojo":
                        badge_cls, badge_txt = "nl-badge-red", "Alerta Critica"
                    elif seguridad == "amarillo":
                        badge_cls, badge_txt = "nl-badge-amber", "Revision"
                    else:
                        badge_cls, badge_txt = "nl-badge-green", "Normal"

                    with st.expander(f"Documento {indice}: {nombre}", expanded=(indice == 1)):
                        st.markdown(
                            f"""
                            <div class="nl-doc-header-bar">
                                <div class="nl-doc-title">{html.escape(nombre)}</div>
                                <div class="nl-badges-row">
                                    <span class="nl-badge nl-badge-blue">{ext}</span>
                                    <span class="nl-badge {badge_cls}">{badge_txt}</span>
                                    {badge_mem}
                                    <span class="nl-badge nl-badge-blue">IPs: {len(datos.get('ips', []))}</span>
                                    <span class="nl-badge nl-badge-blue">URLs: {len(datos.get('enlaces', []))}</span>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                        mostrar_alertas_phishing(datos)

                        tab_rep, tab_ent = st.tabs(["Reporte Detallado", "Entidades e Indicadores"])
                        with tab_rep:
                            st.markdown(f'<div class="nl-report-doc">\n\n{reporte}\n\n</div>', unsafe_allow_html=True)
                        with tab_ent:
                            renderizar_entidades(datos)
            else:
                datos = st.session_state.datos_escudo or {}
                seguridad = datos.get("estado_seguridad", "verde")
                if seguridad == "rojo":
                    badge_cls, badge_txt = "nl-badge-red", "Alerta Critica"
                elif seguridad == "amarillo":
                    badge_cls, badge_txt = "nl-badge-amber", "Revision"
                else:
                    badge_cls, badge_txt = "nl-badge-green", "Normal"

                st.markdown(
                    f"""
                    <div class="nl-doc-header-bar">
                        <div class="nl-doc-title">Dictamen Integral del Expediente</div>
                        <div class="nl-badges-row">
                            <span class="nl-badge nl-badge-blue">EXPEDIENTE</span>
                            <span class="nl-badge {badge_cls}">{badge_txt}</span>
                            <span class="nl-badge nl-badge-blue">IPs: {len(datos.get('ips', []))}</span>
                            <span class="nl-badge nl-badge-blue">URLs: {len(datos.get('enlaces', []))}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

                mostrar_alertas_phishing(datos)

                tab_rep, tab_ent = st.tabs(["Dictamen Detallado", "Entidades e Indicadores"])
                with tab_rep:
                    st.markdown(
                        f'<div class="nl-report-doc">\n\n{st.session_state.reporte_actual}\n\n</div>',
                        unsafe_allow_html=True
                    )
                with tab_ent:
                    renderizar_entidades(datos)
        else:
            st.markdown(
                """
                <div style="background:#121625; border:1px dashed rgba(146,155,178,0.22); border-radius:14px;
                            padding:42px 24px; text-align:center; margin-top:10px;">
                    <div style="color:#F3F5FC; font-size:1.05rem; font-weight:600;">
                        Listo para iniciar el analisis documental o consultar tu memoria
                    </div>
                    <div style="color:#929BB2; font-size:0.86rem; margin-top:6px;">
                        Carga hasta 6 documentos en el panel lateral para auditarlos, o activa
                        <strong>NexLuk Assistant</strong> arriba a la derecha para preguntarle sobre
                        documentos y acuerdos previos sin subir archivos.
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

    if col_assistant is not None:
        with col_assistant:
            renderizar_panel_asistente(api_key, modo_seleccionado, contexto_usuario)

with tab_historial:
    renderizar_historial_boveda(contexto_usuario)