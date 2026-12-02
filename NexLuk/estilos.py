import streamlit as st


def aplicar_estilos():
    try:
        st.set_page_config(
            page_title="NexLuk Core 2.0",
            page_icon="N",
            layout="wide",
            initial_sidebar_state="expanded"
        )
    except Exception:
        pass

    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {
            --bg-main: #0B0D17;
            --bg-panel: #121625;
            --bg-panel-alt: #181F31;
            --accent-blue: #536DFF;
            --accent-violet: #8875FF;
            --text-primary: #F3F5FC;
            --text-secondary: #929BB2;
            --status-green: #21C995;
            --status-amber: #F59E0B;
            --status-red: #EF4444;
            --border-subtle: rgba(146, 155, 178, 0.14);
        }

        html, body, [class*="css"], .stApp {
            background-color: var(--bg-main) !important;
            color: var(--text-primary);
            font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
        }

        /* Optimizacion del espacio horizontal y vertical */
        .block-container {
            padding-top: 1.25rem !important;
            padding-bottom: 2rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            max-width: 100% !important;
        }

        header[data-testid="stHeader"] {
            background-color: rgba(11, 13, 23, 0.85) !important;
            backdrop-filter: blur(8px);
        }

        h1, h2, h3, h4 {
            color: var(--text-primary) !important;
            font-weight: 600;
            letter-spacing: -0.01em;
        }

        /* ================= BARRA SUPERIOR ================= */
        .nl-topbar {
            background: linear-gradient(135deg, #121625 0%, #151B2E 100%);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 18px 24px;
            margin-bottom: 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
        }
        .nl-topbar-left {
            display: flex;
            align-items: center;
            gap: 14px;
        }
        .nl-logo-box {
            width: 44px;
            height: 44px;
            border-radius: 11px;
            background: linear-gradient(135deg, rgba(83, 109, 255, 0.22), rgba(136, 117, 255, 0.22));
            border: 1px solid rgba(83, 109, 255, 0.45);
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }
        .nl-title-row {
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }
        .nl-main-title {
            font-size: 1.45rem;
            font-weight: 700;
            color: var(--text-primary);
            letter-spacing: -0.02em;
            line-height: 1.15;
        }
        .nl-version-badge {
            background: rgba(83, 109, 255, 0.16);
            color: #93A6FF;
            border: 1px solid rgba(83, 109, 255, 0.35);
            font-size: 0.68rem;
            font-weight: 600;
            padding: 3px 9px;
            border-radius: 20px;
            letter-spacing: 0.06em;
        }
        .nl-subtitle {
            color: var(--text-secondary);
            font-size: 0.84rem;
            margin-top: 3px;
        }
        .nl-topbar-right {
            display: flex;
            align-items: center;
            gap: 10px;
            flex-wrap: wrap;
        }
        .nl-section-pill {
            background: var(--bg-panel-alt);
            color: var(--text-secondary);
            border: 1px solid var(--border-subtle);
            border-radius: 20px;
            padding: 5px 12px;
            font-size: 0.74rem;
            font-weight: 500;
        }
        .nl-status-pill {
            background: rgba(33, 201, 149, 0.12);
            color: var(--status-green);
            border: 1px solid rgba(33, 201, 149, 0.32);
            border-radius: 20px;
            padding: 5px 12px;
            font-size: 0.74rem;
            font-weight: 600;
            display: inline-flex;
            align-items: center;
            gap: 6px;
        }
        .nl-status-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: var(--status-green);
            display: inline-block;
        }

        /* ================= ZONA DE BIENVENIDA ================= */
        .nl-welcome {
            background: var(--bg-panel);
            border: 1px solid var(--border-subtle);
            border-left: 3px solid var(--accent-blue);
            border-radius: 12px;
            padding: 14px 20px;
            margin-bottom: 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .nl-welcome-title {
            color: var(--text-primary);
            font-size: 1.02rem;
            font-weight: 600;
            margin: 0;
        }
        .nl-welcome-desc {
            color: var(--text-secondary);
            font-size: 0.85rem;
            margin: 3px 0 0 0;
        }

        /* ================= TARJETAS KPI ================= */
        .nl-kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 14px;
            margin-bottom: 20px;
        }
        .nl-kpi-card {
            background: var(--bg-panel);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 16px 18px;
            transition: border-color 0.2s ease, transform 0.2s ease;
        }
        .nl-kpi-card:hover {
            border-color: rgba(83, 109, 255, 0.45);
            transform: translateY(-1px);
        }
        .nl-kpi-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }
        .nl-kpi-label {
            color: var(--text-secondary);
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }
        .nl-kpi-icon {
            width: 30px;
            height: 30px;
            border-radius: 8px;
            background: var(--bg-panel-alt);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .nl-kpi-value {
            color: var(--text-primary);
            font-size: 1.55rem;
            font-weight: 700;
            line-height: 1.1;
        }
        .nl-kpi-sub {
            color: var(--text-secondary);
            font-size: 0.75rem;
            margin-top: 6px;
        }

        /* ================= TITULOS DE SECCION ================= */
        .nl-section-heading {
            display: flex;
            align-items: center;
            justify-content: space-between;
            color: var(--text-secondary);
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin: 20px 0 12px 0;
            padding-bottom: 8px;
            border-bottom: 1px solid var(--border-subtle);
        }

        /* ================= PANELES DE DOCUMENTO Y REPORTE ================= */
        .nl-doc-header-bar {
            background: var(--bg-panel-alt);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            padding: 12px 16px;
            margin-bottom: 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }
        .nl-doc-title {
            color: var(--text-primary);
            font-size: 0.96rem;
            font-weight: 600;
        }
        .nl-badges-row {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            align-items: center;
        }
        .nl-badge {
            font-size: 0.70rem;
            font-weight: 600;
            padding: 3px 9px;
            border-radius: 6px;
            letter-spacing: 0.04em;
            text-transform: uppercase;
        }
        .nl-badge-blue {
            background: rgba(83, 109, 255, 0.16);
            color: #93A6FF;
            border: 1px solid rgba(83, 109, 255, 0.35);
        }
        .nl-badge-green {
            background: rgba(33, 201, 149, 0.14);
            color: var(--status-green);
            border: 1px solid rgba(33, 201, 149, 0.32);
        }
        .nl-badge-amber {
            background: rgba(245, 158, 11, 0.14);
            color: #FBBF24;
            border: 1px solid rgba(245, 158, 11, 0.32);
        }
        .nl-badge-red {
            background: rgba(239, 68, 68, 0.14);
            color: #F87171;
            border: 1px solid rgba(239, 68, 68, 0.32);
        }

        /* Documento corporativo para el reporte */
        .nl-report-doc {
            background: var(--bg-panel);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 24px 28px;
            line-height: 1.72;
            color: #E5E9F5;
            font-size: 0.92rem;
        }
        .nl-report-doc h1, .nl-report-doc h2, .nl-report-doc h3 {
            color: #F3F5FC !important;
            border-bottom: 1px solid var(--border-subtle);
            padding-bottom: 6px;
            margin-top: 18px;
        }
        .nl-report-doc strong {
            color: #FFFFFF;
        }
        .nl-report-doc ul, .nl-report-doc ol {
            padding-left: 20px;
        }

        /* ================= NEXLUK ASSISTANT ================= */
        .nl-assistant-header {
            background: linear-gradient(135deg, #121625 0%, #181F31 100%);
            border: 1px solid var(--border-subtle);
            border-radius: 12px 12px 0 0;
            padding: 14px 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .nl-assistant-brand {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .nl-assistant-avatar {
            width: 32px;
            height: 32px;
            border-radius: 9px;
            background: linear-gradient(135deg, #536DFF, #8875FF);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .nl-assistant-name {
            color: var(--text-primary);
            font-size: 0.92rem;
            font-weight: 600;
            line-height: 1.2;
        }
        .nl-assistant-sub {
            color: var(--text-secondary);
            font-size: 0.72rem;
        }
        .nl-msg-row-user {
            display: flex;
            justify-content: flex-end;
            margin-bottom: 10px;
        }
        .nl-msg-row-ai {
            display: flex;
            justify-content: flex-start;
            margin-bottom: 10px;
        }
        .nl-bubble-user {
            background: linear-gradient(135deg, #536DFF 0%, #6B7BFF 100%);
            color: #FFFFFF;
            padding: 10px 14px;
            border-radius: 12px 12px 3px 12px;
            max-width: 88%;
            font-size: 0.86rem;
            line-height: 1.5;
        }
        .nl-bubble-ai {
            background: var(--bg-panel-alt);
            border: 1px solid var(--border-subtle);
            color: var(--text-primary);
            padding: 10px 14px;
            border-radius: 12px 12px 12px 3px;
            max-width: 92%;
            font-size: 0.86rem;
            line-height: 1.55;
        }
        .nl-msg-meta {
            font-size: 0.66rem;
            color: var(--text-secondary);
            margin-bottom: 3px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }

        /* Componentes nativos de Streamlit refinados */
        div[data-testid="stExpander"] {
            background-color: var(--bg-panel);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            margin-bottom: 12px;
        }
        div[data-testid="stTabs"] button[data-baseweb="tab"] {
            color: var(--text-secondary);
            font-weight: 500;
            font-size: 0.84rem;
        }
        div[data-testid="stTabs"] button[aria-selected="true"] {
            color: var(--text-primary) !important;
            border-bottom-color: var(--accent-blue) !important;
        }
        .stTextInput input {
            background-color: var(--bg-panel-alt) !important;
            border: 1px solid var(--border-subtle) !important;
            border-radius: 10px !important;
            color: var(--text-primary) !important;
        }
        .stTextInput input:focus {
            border-color: var(--accent-blue) !important;
        }
        .stAlert {
            border-radius: 10px;
            border: 1px solid var(--border-subtle);
        }
        </style>
        """,
        unsafe_allow_html=True
    )