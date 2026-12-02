import os
import streamlit as st


def _formatear_tamano(num_bytes):
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def dibujar_sidebar():
    with st.sidebar:
        st.markdown(
            """
            <style>
                section[data-testid="stSidebar"] {
                    background-color: #0E1220 !important;
                    border-right: 1px solid rgba(146, 155, 178, 0.14);
                }
                .sb-brand {
                    background: linear-gradient(135deg, #121625 0%, #181F31 100%);
                    border: 1px solid rgba(83, 109, 255, 0.30);
                    border-radius: 12px;
                    padding: 14px;
                    margin-bottom: 14px;
                    display: flex;
                    align-items: center;
                    gap: 12px;
                }
                .sb-logo {
                    width: 36px;
                    height: 36px;
                    border-radius: 9px;
                    background: linear-gradient(135deg, #536DFF, #8875FF);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    flex-shrink: 0;
                }
                .sb-brand-name {
                    color: #F3F5FC;
                    font-size: 1.02rem;
                    font-weight: 700;
                    line-height: 1.15;
                }
                .sb-brand-tag {
                    color: #929BB2;
                    font-size: 0.70rem;
                    margin-top: 2px;
                }
                .sb-module {
                    color: #929BB2;
                    font-size: 0.68rem;
                    font-weight: 600;
                    text-transform: uppercase;
                    letter-spacing: 0.09em;
                    margin: 16px 0 8px 0;
                    padding-bottom: 5px;
                    border-bottom: 1px solid rgba(146, 155, 178, 0.14);
                    display: flex;
                    align-items: center;
                    gap: 6px;
                }
                .sb-cap-row {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    font-size: 0.74rem;
                    color: #929BB2;
                    margin: 10px 0 5px 0;
                }
                .sb-cap-pill {
                    background: #181F31;
                    color: #93A6FF;
                    border: 1px solid rgba(83, 109, 255, 0.32);
                    font-weight: 600;
                    padding: 2px 8px;
                    border-radius: 12px;
                    font-size: 0.70rem;
                }
                .sb-bar-bg {
                    width: 100%;
                    height: 5px;
                    background: #181F31;
                    border-radius: 6px;
                    overflow: hidden;
                    margin-bottom: 10px;
                }
                .sb-bar-fill {
                    height: 100%;
                    border-radius: 6px;
                    transition: width 0.25s ease;
                }
                .sb-doc-card {
                    background: #121625;
                    border: 1px solid rgba(146, 155, 178, 0.14);
                    border-radius: 9px;
                    padding: 8px 10px;
                    margin-bottom: 6px;
                }
                .sb-doc-name {
                    color: #F3F5FC;
                    font-size: 0.78rem;
                    font-weight: 600;
                    white-space: nowrap;
                    overflow: hidden;
                    text-overflow: ellipsis;
                    margin-bottom: 4px;
                }
                .sb-doc-meta {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    font-size: 0.68rem;
                    color: #929BB2;
                }
                .sb-doc-ext {
                    background: rgba(83, 109, 255, 0.16);
                    color: #93A6FF;
                    padding: 1px 6px;
                    border-radius: 5px;
                    font-weight: 600;
                    font-size: 0.64rem;
                }
                section[data-testid="stSidebar"] button[kind="primary"] {
                    background: linear-gradient(135deg, #536DFF 0%, #7368FF 100%);
                    border: none;
                    color: #FFFFFF;
                    font-weight: 600;
                    letter-spacing: 0.02em;
                    border-radius: 10px;
                    padding: 0.65rem 1rem;
                    margin-top: 10px;
                    box-shadow: 0 6px 18px rgba(83, 109, 255, 0.32);
                }
                section[data-testid="stSidebar"] button[kind="primary"]:hover {
                    background: linear-gradient(135deg, #435EF2 0%, #6357F5 100%);
                    box-shadow: 0 8px 22px rgba(83, 109, 255, 0.45);
                }
            </style>
            """,
            unsafe_allow_html=True,
        )

        # A. Identidad del sistema
        st.markdown(
            """
            <div class="sb-brand">
                <div class="sb-logo">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
                        <path d="M12 2L20 7V17L12 22L4 17V7L12 2Z" stroke="#FFFFFF" stroke-width="2"/>
                        <path d="M12 7L16 9.5V14.5L12 17L8 14.5V9.5L12 7Z" fill="#FFFFFF"/>
                    </svg>
                </div>
                <div>
                    <div class="sb-brand-name">NexLuk Core</div>
                    <div class="sb-brand-tag">CORE 2.0 | Control Center</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # B. Acceso y credenciales
        st.markdown('<div class="sb-module">B. Acceso y Credenciales</div>', unsafe_allow_html=True)
        api_key = st.text_input(
            "Credencial API Gemini",
            type="password",
            placeholder="AIza... (Clave API Gemini)",
            label_visibility="collapsed",
        )

        # C. Configuracion de analisis
        st.markdown('<div class="sb-module">C. Configuracion de Analisis</div>', unsafe_allow_html=True)
        modo_seleccionado = st.selectbox(
            "Directiva de Operacion",
            options=["cotidiano", "legal", "auditor"],
            format_func=lambda x: x.capitalize(),
        )

        # D. Ingesta documental
        st.markdown('<div class="sb-module">D. Ingesta Documental</div>', unsafe_allow_html=True)
        archivos_subidos = st.file_uploader(
            "Cargar documentos (max. 6)",
            type=["txt", "pdf", "png", "jpg", "jpeg", "eml", "msg"],
            accept_multiple_files=True,
            key="cargador_documentos",
        )

        total_archivos = len(archivos_subidos) if archivos_subidos else 0
        if total_archivos > 6:
            st.error("Limite excedido: solo puedes cargar hasta 6 documentos.")
            archivos_subidos = archivos_subidos[:6]
            total_archivos = 6

        porcentaje = int((total_archivos / 6) * 100)
        color_barra = "#21C995" if total_archivos < 5 else ("#F59E0B" if total_archivos == 5 else "#536DFF")

        st.markdown(
            f"""
            <div class="sb-cap-row">
                <span>Capacidad de ingesta</span>
                <span class="sb-cap-pill">{total_archivos} / 6</span>
            </div>
            <div class="sb-bar-bg">
                <div class="sb-bar-fill" style="width: {porcentaje}%; background: {color_barra};"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if archivos_subidos:
            for indice, archivo in enumerate(archivos_subidos, start=1):
                ext = os.path.splitext(archivo.name)[1].replace(".", "").upper() or "DOC"
                tamano = _formatear_tamano(archivo.size)
                st.markdown(
                    f"""
                    <div class="sb-doc-card" title="{archivo.name}">
                        <div class="sb-doc-name">{indice}. {archivo.name}</div>
                        <div class="sb-doc-meta">
                            <span class="sb-doc-ext">{ext}</span>
                            <span>{tamano}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # E. Tipo de auditoria
        st.markdown('<div class="sb-module">E. Tipo de Auditoria</div>', unsafe_allow_html=True)
        modo_auditoria = st.radio(
            "Modo de procesamiento",
            options=["Auditoria individual", "Auditoria de expediente"],
            index=0,
            label_visibility="collapsed",
        )
        st.session_state.modo_auditoria = modo_auditoria

        # F. Ejecucion
        st.markdown('<div class="sb-module">F. Ejecucion</div>', unsafe_allow_html=True)
        ejecutar = st.button(
            "Iniciar Analisis Documental",
            type="primary",
            use_container_width=True,
        )

        return api_key, modo_seleccionado, archivos_subidos, modo_auditoria, ejecutar