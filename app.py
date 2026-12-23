import os
import re
import glob
import sqlite3
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
from PIL import Image
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from streamlit_option_menu import option_menu
import folium
from streamlit_folium import st_folium

# --- CONFIGURACIÓN GENERAL ---
st.set_page_config(
    layout="wide",
    page_title="Dashboard TFG | Planta HVO",
    page_icon="🌿"
)

DB_PATH = 'proyecto_tfg.db'
PLANOS_DIR = 'planos'
os.makedirs(PLANOS_DIR, exist_ok=True)

COORDENADAS = {
    'Huelva': (37.1850, -6.9060),
    'Algeciras': (36.1333, -5.4333),
    'Cartagena': (37.5833, -0.9667),
}

CATEGORIAS_PLANOS = [
    "01. Situación",
    "02. Emplazamiento",
    "03. Diagrama de flujo",
    "04. Distribución en planta",
    "05. Plano de planta acotado (equipos principales)",
    "06. Plano detallado de equipo (planta, alzado y sección)",
    "07. Diagramas y/o planos de instrumentación y control",
    "08. Tuberías y bombas de proceso",
    "09. Abastecimiento y saneamiento",
    "10. Protección contra incendios",
    "11. Servicios auxiliares",
    "12. Diagrama unifilar y cuadros de control eléctricos",
    "13. Planos de iluminación",
]

# --- FORMATEO NUMÉRICO ESPAÑOL ---
def fmt_es(valor: float, decimales: int = 0) -> str:
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")

def acortar(texto: str, max_len: int = 22) -> str:
    texto = str(texto).strip()
    return texto if len(texto) <= max_len else texto[:max_len - 1].rstrip() + "…"

# --- INTERRUPTOR DE TEMA EN BARRA LATERAL ---
with st.sidebar:
    st.markdown("### 🏭 Planta HVO (85 kt/año)")
    st.caption("Panel de control del TFG · UNE 157001")
    dark_mode = st.toggle("🌙 Modo Oscuro", value=True)
    st.divider()

# --- ESTILOS CSS DINÁMICOS (OSCURO / CLARO + RESPONSIVE MÓVIL) ---
CSS_COMMON = """
    .block-container {
        padding-top: 3.5rem !important;
    }
    section[data-testid="stSidebar"] iframe {
        background: transparent !important;
        border-radius: 12px;
    }
    button[data-baseweb="tab-border"],
    div[data-testid="stTabs"] button[aria-label*="scroll"],
    div[data-testid="stTabs"] [role="tablist"] {
        background: transparent !important;
    }
    @media (max-width: 640px) {
        .block-container {
            padding-top: 3.8rem !important;
            padding-left: 0.85rem !important;
            padding-right: 0.85rem !important;
        }
        .hero-box {
            padding: 1.05rem 1.1rem !important;
            margin-bottom: 1rem !important;
        }
        .hero-badge {
            font-size: 0.7rem !important;
            padding: 0.2rem 0.6rem !important;
        }
        .hero-title {
            font-size: 1.55rem !important;
            line-height: 1.2 !important;
        }
        .hero-subtitle {
            font-size: 0.88rem !important;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.35rem !important;
        }
        div[data-testid="stMetricValue"] > div {
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            line-height: 1.2 !important;
        }
    }
"""

CSS_DARK = f"""
<style>
    {CSS_COMMON}
    [data-testid="stAppViewContainer"] {{
        background: radial-gradient(circle at 15% 10%, #09261E 0%, #0B1120 45%, #070B14 100%);
        background-attachment: fixed;
        color: #F1F5F9;
    }}
    [data-testid="stHeader"] {{
        background: rgba(11, 17, 32, 0.92) !important;
        backdrop-filter: blur(8px);
    }}
        /* Iconos generales de la cabecera visibles en modo oscuro */
    [data-testid="stHeader"] button,
    [data-testid="stHeader"] span,
    [data-testid="stHeader"] svg {{
        color: #E2E8F0 !important;
        fill: #E2E8F0 !important;
    }}

    /* Botón >> del menú lateral siempre visible y destacado en reposo */
    [data-testid="stExpandSidebarButton"],
    [data-testid="stExpandSidebarButton"] button,
    [data-testid="stSidebarCollapsedControl"] button,
    [data-testid="collapsedControl"] {{
        background-color: rgba(30, 41, 59, 0.92) !important;
        border: 1px solid rgba(52, 211, 153, 0.45) !important;
        border-radius: 8px !important;
    }}
    [data-testid="stExpandSidebarButton"] span,
    [data-testid="stExpandSidebarButton"] svg,
    [data-testid="stSidebarCollapsedControl"] span,
    [data-testid="stSidebarCollapsedControl"] svg,
    [data-testid="collapsedControl"] svg {{
        color: #34D399 !important;
        fill: #34D399 !important;
    }}

    }}
        section[data-testid="stSidebar"],
    section[data-testid="stSidebar"] > div:first-child,
    [data-testid="stSidebarContent"] {{
        background: linear-gradient(180deg, #0F172A 0%, #0B1120 100%) !important;
        background-color: #0F172A !important;
        border-right: 1px solid rgba(148, 163, 184, 0.14) !important;
    }}

    [data-testid="stSidebar"] * {{
        color: #E2E8F0;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: rgba(15, 23, 42, 0.78);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(148, 163, 184, 0.18) !important;
        border-radius: 12px;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
    }}
    h1, h2, h3, h4, h5, p, li, label, .stMarkdown {{
        color: #E2E8F0;
    }}
    div[data-testid="stMetricValue"] {{
        font-size: 1.75rem;
        font-weight: 700;
        color: #34D399 !important;
    }}
    div[data-testid="stMetricLabel"] {{
        font-size: 0.9rem;
        font-weight: 600;
        color: #94A3B8 !important;
    }}
    [data-testid="stMetricDelta"] {{
        background-color: rgba(16, 185, 129, 0.16) !important;
        color: #6EE7B7 !important;
        border: 1px solid rgba(16, 185, 129, 0.35);
        border-radius: 999px;
        padding: 2px 10px;
        width: fit-content;
    }}
    [data-testid="stMetricDelta"] svg {{
        fill: #6EE7B7 !important;
    }}
    button[data-baseweb="tab"] {{
        font-weight: 600;
        color: #94A3B8 !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: #34D399 !important;
    }}
    .hero-box {{
        padding: 1.6rem 2rem;
        margin-bottom: 1.5rem;
        border-radius: 16px;
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.16) 0%, rgba(15, 23, 42, 0.85) 65%);
        border: 1px solid rgba(52, 211, 153, 0.30);
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
    }}
    .hero-badge {{
        display: inline-block;
        padding: 0.25rem 0.75rem;
        margin-bottom: 0.6rem;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #34D399;
        background: rgba(16, 185, 129, 0.15);
        border: 1px solid rgba(52, 211, 153, 0.35);
        border-radius: 999px;
    }}
    .hero-title {{
        font-size: clamp(2.0rem, 3.8vw, 3.2rem);
        font-weight: 800;
        line-height: 1.14;
        letter-spacing: -0.03em;
        margin: 0;
        background: linear-gradient(90deg, #FFFFFF 0%, #A7F3D0 55%, #34D399 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}
    .hero-subtitle {{
        margin-top: 0.55rem;
        margin-bottom: 0;
        font-size: 1.0rem;
        color: #94A3B8;
    }}
</style>
"""

CSS_LIGHT = f"""
<style>
    {CSS_COMMON}
    [data-testid="stAppViewContainer"] {{
        background: linear-gradient(135deg, #F8FAFC 0%, #E6F4EC 55%, #EFF6F3 100%);
        background-attachment: fixed;
        color: #1E293B;
    }}
    [data-testid="stHeader"] {{
        background: rgba(248, 250, 252, 0.92) !important;
        backdrop-filter: blur(8px);
    }}
    [data-testid="stExpandSidebarButton"] button,
    [data-testid="collapsedControl"] {{
        color: #0F172A !important;
        background: rgba(255, 255, 255, 0.92) !important;
        border: 1px solid rgba(15, 23, 42, 0.15) !important;
        border-radius: 8px !important;
    }}
        section[data-testid="stSidebar"],
    section[data-testid="stSidebar"] > div:first-child,
    [data-testid="stSidebarContent"] {{
        background: linear-gradient(180deg, #F1F5F9 0%, #E2E8F0 100%) !important;
        background-color: #F1F5F9 !important;
        border-right: 1px solid rgba(15, 23, 42, 0.08) !important;
    }}

    [data-testid="stSidebar"] * {{
        color: #1E293B;
    }}
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: rgba(255, 255, 255, 0.90);
        border: 1px solid rgba(15, 23, 42, 0.08) !important;
        border-radius: 12px;
        box-shadow: 0 2px 12px rgba(15, 23, 42, 0.06);
    }}
    h1, h2, h3, h4, h5, p, li, label, .stMarkdown {{
        color: #1E293B;
    }}
    div[data-testid="stMetricValue"] {{
        font-size: 1.75rem;
        font-weight: 700;
        color: #1B7A4E !important;
    }}
    div[data-testid="stMetricLabel"] {{
        font-size: 0.9rem;
        font-weight: 600;
        color: #475569 !important;
    }}
    button[data-baseweb="tab"] {{
        font-weight: 600;
        color: #475569 !important;
    }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: #1B7A4E !important;
    }}
    .hero-box {{
        padding: 1.6rem 2rem;
        margin-bottom: 1.5rem;
        border-radius: 16px;
        background: linear-gradient(135deg, #FFFFFF 0%, #E6F4EC 100%);
        border: 1px solid rgba(27, 122, 78, 0.22);
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.07);
    }}
    .hero-badge {{
        display: inline-block;
        padding: 0.25rem 0.75rem;
        margin-bottom: 0.6rem;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #1B7A4E;
        background: rgba(27, 122, 78, 0.10);
        border: 1px solid rgba(27, 122, 78, 0.25);
        border-radius: 999px;
    }}
    .hero-title {{
        font-size: clamp(2.0rem, 3.8vw, 3.2rem);
        font-weight: 800;
        line-height: 1.14;
        letter-spacing: -0.03em;
        margin: 0;
        background: linear-gradient(90deg, #0F172A 0%, #1B7A4E 70%, #10B981 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}
    .hero-subtitle {{
        margin-top: 0.55rem;
        margin-bottom: 0;
        font-size: 1.0rem;
        color: #475569;
    }}
</style>
"""

st.markdown(CSS_DARK if dark_mode else CSS_LIGHT, unsafe_allow_html=True)

# Colores principales según el modo activo
PRIMARY_COLOR = "#10B981" if dark_mode else "#1B7A4E"
SECONDARY_COLOR = "#F59E0B" if dark_mode else "#D97706"
NEUTRAL_COLOR = "#94A3B8" if dark_mode else "#64748B"
ACCENT_BLUE = "#38BDF8" if dark_mode else "#0284C7"
SCALE_GREEN = "Emrld" if dark_mode else "Greens"

# --- FUNCIONES DE BASE DE DATOS Y GRÁFICAS ---
def load_data(table_name: str) -> pd.DataFrame:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    except Exception as e:
        st.error(f"Error al cargar la tabla '{table_name}': {e}")
        return pd.DataFrame()

def save_data(df: pd.DataFrame, table_name: str):
    df_clean = df.copy()
    if 'id' in df_clean.columns:
        df_clean['id'] = range(1, len(df_clean) + 1)
    with sqlite3.connect(DB_PATH) as conn:
        df_clean.to_sql(table_name, conn, if_exists='replace', index=False)

def safe_filename(name: str) -> str:
    return re.sub(r'[^a-zA-Z0-9._-]', '_', name)

def style_fig(fig: go.Figure) -> go.Figure:
    """Adapta cualquier gráfica Plotly al modo oscuro/claro y a pantallas móviles."""
    if dark_mode:
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(15, 23, 42, 0.82)",
            plot_bgcolor="rgba(0, 0, 0, 0)",
            font=dict(color="#F1F5F9", size=12),
            title_font=dict(color="#FFFFFF", size=15),
            legend=dict(font=dict(color="#E2E8F0", size=11)),
        )
        fig.update_xaxes(
            tickfont=dict(color="#CBD5E1"),
            title_font=dict(color="#F1F5F9"),
            gridcolor="rgba(148, 163, 184, 0.16)",
            linecolor="rgba(148, 163, 184, 0.30)",
            zerolinecolor="rgba(148, 163, 184, 0.25)",
        )
        fig.update_yaxes(
            tickfont=dict(color="#CBD5E1"),
            title_font=dict(color="#F1F5F9"),
            gridcolor="rgba(148, 163, 184, 0.16)",
            linecolor="rgba(148, 163, 184, 0.30)",
            zerolinecolor="rgba(148, 163, 184, 0.25)",
        )
    else:
        fig.update_layout(
            template="plotly_white",
            paper_bgcolor="rgba(255, 255, 255, 0.92)",
            plot_bgcolor="rgba(0, 0, 0, 0)",
            font=dict(color="#1E293B", size=12),
            title_font=dict(color="#0F172A", size=15),
            legend=dict(font=dict(color="#1E293B", size=11)),
        )
        fig.update_xaxes(
            tickfont=dict(color="#334155"),
            title_font=dict(color="#0F172A"),
            gridcolor="rgba(15, 23, 42, 0.08)",
        )
        fig.update_yaxes(
            tickfont=dict(color="#334155"),
            title_font=dict(color="#0F172A"),
            gridcolor="rgba(15, 23, 42, 0.08)",
        )
    return fig

def render_chart(fig: go.Figure, **kwargs):
    """Muestra la gráfica evitando que Streamlit sobrescriba los colores."""
    st.plotly_chart(fig, theme=None, **kwargs)

def add_satellite_layer(mapa: folium.Map):
    """Añade capa satélite gratuita (Esri) + control de capas."""
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery",
        name="Vista Satélite",
        overlay=False,
        control=True
    ).add_to(mapa)
    folium.LayerControl().add_to(mapa)

# --- MENÚ LATERAL (SIN ESQUINAS BLANCAS EN MODO OSCURO) ---
menu_styles_dark = {
    "container": {
        "background-color": "#0F172A",
        "border": "1px solid rgba(148, 163, 184, 0.15)",
        "border-radius": "0px",
        "padding": "6px"
    },
    "menu-title": {"color": "#F8FAFC", "font-size": "0.95rem"},
    "icon": {"color": "#34D399", "font-size": "0.95rem"},
    "nav-link": {
        "color": "#CBD5E1",
        "font-size": "0.9rem",
        "border-radius": "8px",
        "--hover-color": "rgba(16, 185, 129, 0.15)"
    },
    "nav-link-selected": {
        "background-color": "#10B981",
        "color": "#06281E",
        "font-weight": "700"
    },
}

menu_styles_light = {
    "container": {
        "background-color": "#F1F5F9",
        "border": "1px solid rgba(15, 23, 42, 0.08)",
        "border-radius": "0px",
        "padding": "6px"
    },
    "menu-title": {"color": "#0F172A", "font-size": "0.95rem"},
    "icon": {"color": "#1B7A4E", "font-size": "0.95rem"},
    "nav-link": {
        "color": "#334155",
        "font-size": "0.9rem",
        "border-radius": "8px",
        "--hover-color": "rgba(27, 122, 78, 0.10)"
    },
    "nav-link-selected": {
        "background-color": "#1B7A4E",
        "color": "#FFFFFF",
        "font-weight": "700"
    },
}

with st.sidebar:
    choice = option_menu(
        menu_title="Estructura del Proyecto",
        options=[
            "1. Justificación",
            "2. Objeto y Alcance",
            "3. Tamaño del Proyecto",
            "4. Estudio de Localización",
            "5. Estudio Técnico",
            "6. Diagrama de Gantt",
            "7. Anexos",
            "8. Planos",
            "9. Presupuesto"
        ],
        icons=[
            "book", "bullseye", "bar-chart-line",
            "geo-alt", "gear", "calendar-range",
            "folder2-open", "map", "cash-coin"
        ],
        menu_icon="diagram-3",
        default_index=0,
        styles=menu_styles_dark if dark_mode else menu_styles_light
    )
    st.divider()
    st.markdown(
        "<div style='font-size:0.82rem; line-height:1.5;'>"
        "✍️ <strong>Diego Mañuico Llamoca</strong><br>"
        "<span style='font-size:0.75rem; opacity:0.75;'>TFG Planta HVO · proyecto_tfg.db</span>"
        "</div>",
        unsafe_allow_html=True
    )

# --- ENCABEZADO HERO PRINCIPAL CON FIRMA ---
author_border = "rgba(148, 163, 184, 0.22)" if dark_mode else "rgba(27, 122, 78, 0.18)"
author_label = "#94A3B8" if dark_mode else "#64748B"
author_name = "#F8FAFC" if dark_mode else "#0F172A"

st.markdown(f"""
<div class="hero-box">
    <div class="hero-badge">TFG · Ingeniería Química · UNE 157001</div>
    <h1 class="hero-title">Planta Industrial de Diésel Renovable (HVO)</h1>
    <p class="hero-subtitle">Producción continua de 85.000 t/año a partir de UCO mediante hidrodesoxigenación e integración térmica de vapor</p>
    <div style="margin-top: 0.9rem; padding-top: 0.7rem; border-top: 1px solid {author_border}; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 0.4rem;">
        <span style="font-size: 0.83rem; color: {author_label};">Universidad de Granada · Grado en Ingeniería Química</span>
        <span style="font-size: 0.88rem; color: {author_label};">Autor: <strong style="color: {author_name}; letter-spacing: 0.02em;">Diego Mañuico Llamoca</strong></span>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# 1. JUSTIFICACIÓN Y MERCADO
# ==============================================================================
if choice == "1. Justificación":
    st.subheader("1. Justificación Normativa y Análisis de Mercado")
    df_mer = load_data('mercado')

    c1, c2, c3 = st.columns(3)
    with c1:
        with st.container(border=True):
            st.markdown("**Marco Europeo (RED III)**")
            st.write("Obligatoriedad de biocarburantes avanzados (Anexo IX-B) y reducción mínima de emisiones ≥ 65%.")
    with c2:
        with st.container(border=True):
            st.markdown("**Marco Nacional (RD 611/2026)**")
            st.write("Impulso al uso de UCO y combustibles renovables drop-in en transporte pesado y marítimo.")
    with c3:
        with st.container(border=True):
            if not df_mer.empty:
                ult = df_mer.sort_values('anyo').iloc[-1]
                margen = ult['precio_hvo_eur_t'] - ult['precio_uco_eur_t']
                st.metric(
                    f"Margen Bruto HVO–UCO ({int(ult['anyo'])})",
                    f"{fmt_es(margen)} €/t",
                    f"HVO: {fmt_es(ult['precio_hvo_eur_t'])} €/t"
                )
            else:
                st.info("Sin datos de mercado.")

    tab_graf, tab_edit = st.tabs(["📊 Gráficos", "✏️ Datos"])
    with tab_graf:
        if not df_mer.empty:
            col_a, col_b = st.columns(2)
            with col_a:
                fig_dem = go.Figure()
                fig_dem.add_trace(go.Bar(x=df_mer['anyo'], y=df_mer['demanda_potencial_kt'], name="Demanda (kt)", marker_color=PRIMARY_COLOR))
                fig_dem.add_trace(go.Bar(x=df_mer['anyo'], y=df_mer['oferta_nacional_kt'], name="Oferta (kt)", marker_color=NEUTRAL_COLOR))
                fig_dem.update_layout(
                    title=dict(text="Demanda Potencial vs.<br>Oferta Nacional (kt/año)", x=0.02),
                    barmode="group",
                    height=390,
                    margin=dict(l=35, r=15, t=65, b=55),
                    legend=dict(orientation="h", yanchor="top", y=-0.20, xanchor="center", x=0.5)
                )
                render_chart(style_fig(fig_dem), use_container_width=True)
            with col_b:
                fig_pre = go.Figure()
                fig_pre.add_trace(go.Scatter(x=df_mer['anyo'], y=df_mer['precio_hvo_eur_t'], name="HVO (€/t)", mode="lines+markers", line=dict(color=PRIMARY_COLOR, width=3)))
                fig_pre.add_trace(go.Scatter(x=df_mer['anyo'], y=df_mer['precio_uco_eur_t'], name="UCO (€/t)", mode="lines+markers", line=dict(color=SECONDARY_COLOR, width=3)))
                fig_pre.update_layout(
                    title=dict(text="Evolución de Precios<br>UCO vs. HVO (€/t)", x=0.02),
                    height=390,
                    margin=dict(l=40, r=15, t=65, b=55),
                    legend=dict(orientation="h", yanchor="top", y=-0.20, xanchor="center", x=0.5)
                )
                render_chart(style_fig(fig_pre), use_container_width=True)
        else:
            st.info("La tabla 'mercado' está vacía.")

    with tab_edit:
        edited = st.data_editor(df_mer, num_rows="dynamic", use_container_width=True, disabled=["id"])
        if st.button("Guardar cambios en Mercado", type="primary"):
            save_data(edited, 'mercado')
            st.success("Tabla 'mercado' actualizada.")
            st.rerun()

# ==============================================================================
# 2. OBJETO Y ALCANCE
# ==============================================================================
elif choice == "2. Objeto y Alcance":
    st.subheader("2. Objeto y Alcance del Proyecto")
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.markdown("#### 🎯 Objeto")
            st.write(
                "Diseño básico y simulación de una planta industrial continua para la producción de "
                "**diésel renovable (HVO)** mediante hidrodesoxigenación (HDO) e isomerización a partir de "
                "aceite usado de cocina (UCO), con integración térmica mediante recuperación de vapor."
            )
    with col2:
        with st.container(border=True):
            st.markdown("#### 📐 Límites de Batería (ISBL / OSBL)")
            st.markdown("""
            * **ISBL:** Pretratamiento de UCO, reacción catalítica HDO, isomerización, separación y fraccionamiento.
            * **OSBL:** Parque de almacenamiento, conexión a red de hidrógeno y logística portuaria / Exolum.
            * **Normativa:** Proyecto redactado conforme a **UNE 157001**.
            """)

# ==============================================================================
# 3. TAMAÑO DEL PROYECTO
# ==============================================================================
elif choice == "3. Tamaño del Proyecto":
    st.subheader("3. Determinación de la Capacidad Productiva")
    capacidad_kt = 85.0
    horas_anyo = 8000

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        with st.container(border=True):
            st.metric("Capacidad Nominal", f"{fmt_es(capacidad_kt * 1000)} t/año")
    with k2:
        with st.container(border=True):
            st.metric("Horas de Operación", f"{fmt_es(horas_anyo)} h/año")
    with k3:
        with st.container(border=True):
            st.metric("Producción Horaria", f"{fmt_es((capacidad_kt * 1000) / horas_anyo, 2)} t/h")
    with k4:
        df_mer = load_data('mercado')
        with st.container(border=True):
            if not df_mer.empty:
                deficit_2030 = (df_mer['demanda_potencial_kt'] - df_mer['oferta_nacional_kt']).iloc[-1]
                cuota = (capacidad_kt / deficit_2030 * 100) if deficit_2030 > 0 else 0
                st.metric("Cobertura Déficit 2030", f"{fmt_es(cuota, 1)} %")
            else:
                st.metric("Cobertura Déficit", "N/D")

    if not df_mer.empty:
        df_mer['deficit_kt'] = df_mer['demanda_potencial_kt'] - df_mer['oferta_nacional_kt']
        fig = px.bar(
            df_mer, x='anyo', y='deficit_kt',
            labels={'anyo': 'Año', 'deficit_kt': 'Déficit (kt/año)'},
            color_discrete_sequence=[ACCENT_BLUE if dark_mode else "#64748B"]
        )
        fig.update_layout(
            title=dict(text="Déficit Nacional Proyectado vs.<br>Capacidad Planta (85 kt/año)", x=0.02),
            height=400,
            margin=dict(l=40, r=15, t=65, b=45)
        )
        fig.add_hline(
            y=capacidad_kt,
            line_dash="dash",
            line_color=PRIMARY_COLOR,
            line_width=2.5,
            annotation_text="Planta: 85 kt/año",
            annotation_font_color="#F8FAFC" if dark_mode else "#0F172A"
        )
        render_chart(style_fig(fig), use_container_width=True)

# ==============================================================================
# 4. ESTUDIO DE LOCALIZACIÓN
# ==============================================================================
elif choice == "4. Estudio de Localización":
    st.subheader("4. Evaluación Multicriterio de Emplazamientos")
    df_loc = load_data('localizacion')

    if not df_loc.empty:
        ganador = df_loc.loc[df_loc['puntuacion_total'].idxmax()]
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            with st.container(border=True):
                st.metric("Emplazamiento Óptimo", ganador['candidato'])
        with k2:
            with st.container(border=True):
                st.metric("Puntuación Máxima", f"{fmt_es(ganador['puntuacion_total'], 1)} / 100")
        with k3:
            with st.container(border=True):
                st.metric("Mejor Coste H₂", f"{fmt_es(df_loc['coste_h2_eur_kg'].min(), 2)} €/kg")
        with k4:
            with st.container(border=True):
                st.metric("Menor Dist. Exolum", f"{fmt_es(df_loc['distancia_exolum_km'].min(), 1)} km")

        tab_radar, tab_mapa, tab_tabla = st.tabs(["🕸️ Radar", "🗺️ Mapa", "📋 Tabla"])

        with tab_radar:
            col_r, col_b = st.columns([3, 2])
            with col_r:
                categorias = ['Calado', 'Coste H₂', 'Exolum', 'Global']
                fig_radar = go.Figure()
                max_cal = df_loc['calado_metros'].max() or 1
                min_h2 = df_loc['coste_h2_eur_kg'].min() or 1
                min_ex = df_loc['distancia_exolum_km'].min() or 1

                for _, row in df_loc.iterrows():
                    vals = [
                        (row['calado_metros'] / max_cal) * 100,
                        (min_h2 / row['coste_h2_eur_kg']) * 100 if row['coste_h2_eur_kg'] > 0 else 0,
                        (min_ex / row['distancia_exolum_km']) * 100 if row['distancia_exolum_km'] > 0 else 0,
                        row['puntuacion_total']
                    ]
                    fig_radar.add_trace(go.Scatterpolar(
                        r=vals + [vals[0]],
                        theta=categorias + [categorias[0]],
                        fill='toself',
                        name=row['candidato']
                    ))
                grid_col = "rgba(148,163,184,0.25)" if dark_mode else "rgba(15,23,42,0.12)"
                tick_col = "#E2E8F0" if dark_mode else "#1E293B"
                fig_radar.update_layout(
                    polar=dict(
                        bgcolor="rgba(0,0,0,0)",
                        radialaxis=dict(visible=True, range=[0, 100], gridcolor=grid_col, tickfont=dict(color=tick_col)),
                        angularaxis=dict(gridcolor=grid_col, tickfont=dict(color=tick_col))
                    ),
                    height=420,
                    margin=dict(l=35, r=35, t=60, b=55),
                    legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="center", x=0.5),
                    title=dict(text="Perfil Comparativo<br>Normalizado (0–100)", x=0.02)
                )
                render_chart(style_fig(fig_radar), use_container_width=True)

            with col_b:
                fig_bar = px.bar(
                    df_loc.sort_values('puntuacion_total', ascending=True),
                    x='puntuacion_total', y='candidato', orientation='h',
                    text='puntuacion_total',
                    color='puntuacion_total', color_continuous_scale=SCALE_GREEN
                )
                fig_bar.update_layout(
                    title=dict(text="Ranking Final", x=0.02),
                    showlegend=False,
                    coloraxis_showscale=False,
                    height=420,
                    margin=dict(l=20, r=20, t=55, b=35),
                    xaxis_title="Puntuación",
                    yaxis_title=""
                )
                render_chart(style_fig(fig_bar), use_container_width=True)

        with tab_mapa:
            m = folium.Map(location=[37.0, -4.5], zoom_start=6, tiles="OpenStreetMap")
            for _, row in df_loc.iterrows():
                coords = COORDENADAS.get(row['candidato'], (37.18, -6.90))
                es_ganador = row['candidato'] == ganador['candidato']
                popup_html = (
                    f"<b>{row['candidato']}</b><br>"
                    f"Puntuación: {row['puntuacion_total']}/100<br>"
                    f"Calado: {row['calado_metros']} m<br>"
                    f"Coste H₂: {row['coste_h2_eur_kg']} €/kg<br>"
                    f"Dist. Exolum: {row['distancia_exolum_km']} km"
                )
                folium.Marker(
                    location=coords,
                    popup=folium.Popup(popup_html, max_width=220),
                    tooltip=f"{row['candidato']} ({row['puntuacion_total']} pts)",
                    icon=folium.Icon(color="green" if es_ganador else "blue", icon="industry", prefix="fa")
                ).add_to(m)
            add_satellite_layer(m)
            st_folium(m, use_container_width=True, height=430, returned_objects=[])

        with tab_tabla:
            st.dataframe(
                df_loc, use_container_width=True, hide_index=True,
                column_config={
                    "candidato": "Emplazamiento",
                    "calado_metros": st.column_config.NumberColumn("Calado", format="%.1f m"),
                    "coste_h2_eur_kg": st.column_config.NumberColumn("Coste H₂", format="%.2f €/kg"),
                    "distancia_exolum_km": st.column_config.NumberColumn("Dist. Exolum", format="%.1f km"),
                    "puntuacion_total": st.column_config.ProgressColumn("Puntuación", min_value=0, max_value=100, format="%.1f"),
                }
            )
            edited_loc = st.data_editor(df_loc, num_rows="dynamic", use_container_width=True, disabled=["id"])
            if st.button("Guardar cambios en Localización", type="primary"):
                save_data(edited_loc, 'localizacion')
                st.success("Tabla 'localizacion' actualizada.")
                st.rerun()
    else:
        st.info("La tabla 'localizacion' está vacía.")

# ==============================================================================
# 5. ESTUDIO TÉCNICO
# ==============================================================================
elif choice == "5. Estudio Técnico":
    st.subheader("5. Balance de Materia, Energía e Integración de Vapor")
    df_bal = load_data('balance')

    if not df_bal.empty:
        row = df_bal.iloc[0]
        uco = float(row['flujo_entrada_uco_t_h'])
        h2_t = float(row['consumo_h2_kg_h']) / 1000.0
        hvo = float(row['produccion_hvo_t_h'])
        vapor_mw = float(row['calor_recuperado_mw'])
        rendimiento = (hvo / uco * 100) if uco > 0 else 0
        subproductos = max(0.1, (uco + h2_t) - hvo)

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            with st.container(border=True):
                st.metric("Alimentación UCO", f"{fmt_es(uco, 2)} t/h")
        with k2:
            with st.container(border=True):
                st.metric("Consumo H₂", f"{fmt_es(row['consumo_h2_kg_h'])} kg/h")
        with k3:
            with st.container(border=True):
                st.metric("Producción HVO", f"{fmt_es(hvo, 2)} t/h", f"Rend: {fmt_es(rendimiento, 1)} %")
        with k4:
            with st.container(border=True):
                st.metric("Calor Recuperado", f"{fmt_es(vapor_mw, 2)} MW")

        tab_sankey, tab_edit = st.tabs(["🔀 Sankey", "✏️ Datos"])
        with tab_sankey:
            fig_sankey = go.Figure(data=[go.Sankey(
                node=dict(
                    pad=18, thickness=22,
                    line=dict(color="rgba(255,255,255,0.25)", width=0.5),
                    label=[
                        f"UCO ({fmt_es(uco, 2)} t/h)",
                        f"H₂ ({fmt_es(h2_t, 2)} t/h)",
                        "HDO + Isom.",
                        f"HVO ({fmt_es(hvo, 2)} t/h)",
                        f"Subprod. ({fmt_es(subproductos, 2)} t/h)"
                    ],
                    color=[SECONDARY_COLOR, ACCENT_BLUE, "#475569", PRIMARY_COLOR, NEUTRAL_COLOR]
                ),
                link=dict(
                    source=[0, 1, 2, 2],
                    target=[2, 2, 3, 4],
                    value=[uco, h2_t, hvo, subproductos],
                    color=["rgba(245,158,11,0.40)", "rgba(56,189,248,0.40)", "rgba(16,185,129,0.50)", "rgba(148,163,184,0.40)"]
                )
            )])
            fig_sankey.update_layout(
                title=dict(text="Flujo Másico Global (t/h)", x=0.02),
                height=400,
                margin=dict(l=12, r=12, t=55, b=20),
                font_size=12
            )
            render_chart(style_fig(fig_sankey), use_container_width=True)

        with tab_edit:
            edited_bal = st.data_editor(df_bal, num_rows="dynamic", use_container_width=True, disabled=["id"])
            if st.button("Guardar cambios en Balance", type="primary"):
                save_data(edited_bal, 'balance')
                st.success("Tabla 'balance' actualizada.")
                st.rerun()
    else:
        st.info("La tabla 'balance' está vacía.")

# ==============================================================================
# 6. DIAGRAMA DE GANTT
# ==============================================================================
elif choice == "6. Diagrama de Gantt":
    st.subheader("6. Planificación Temporal (Diagrama de Gantt)")
    df_gantt = load_data('gantt')
    GANTT_DIR = 'gantt_externo'
    os.makedirs(GANTT_DIR, exist_ok=True)

    if not df_gantt.empty:
        k1, k2, k3 = st.columns(3)
        with k1:
            with st.container(border=True):
                st.metric("Total de Tareas", len(df_gantt))
        with k2:
            with st.container(border=True):
                st.metric("Avance Medio Global", f"{fmt_es(df_gantt['progreso'].mean())} %")
        with k3:
            with st.container(border=True):
                completadas = int((df_gantt['progreso'] >= 100).sum())
                st.metric("Tareas Completadas", f"{completadas} / {len(df_gantt)}")

    tab_g, tab_ext, tab_imp, tab_edit = st.tabs([
        "📅 Cronograma",
        "🖼️ Imagen/PDF",
        "📥 Importar",
        "✏️ Editar"
    ])

    with tab_g:
        if not df_gantt.empty:
            df_plot = df_gantt.copy()
            df_plot['tarea_corta'] = [
                f"T{i+1} · {acortar(t, 18)}" for i, t in enumerate(df_plot['tarea'])
            ]
            fig_gantt = px.timeline(
                df_plot,
                x_start="fecha_inicio",
                x_end="fecha_fin",
                y="tarea_corta",
                color="fase",
                hover_name="tarea",
                hover_data={"tarea_corta": False, "responsable": True, "progreso": True, "fase": True},
                text="progreso"
            )
            fig_gantt.update_traces(texttemplate="%{text}%", textposition="inside")
            fig_gantt.update_yaxes(autorange="reversed", title="", automargin=True)
            fig_gantt.update_xaxes(title="Fecha")
            fig_gantt.update_layout(
                title=dict(text="Cronograma de Ejecución<br>del Proyecto", x=0.02),
                height=560,
                margin=dict(l=10, r=12, t=60, b=105),
                legend=dict(
                    title="",
                    orientation="h",
                    yanchor="top",
                    y=-0.20,
                    xanchor="center",
                    x=0.5
                )
            )
            render_chart(style_fig(fig_gantt), use_container_width=True)
        else:
            st.info("La tabla 'gantt' está vacía. Importa un archivo o añade tareas en la pestaña Editar.")

    with tab_ext:
        st.markdown("Sube el diagrama de Gantt exportado directamente desde **MS Project, PRESTO, GanttProject o Excel**.")
        c_up1, c_up2 = st.columns(2)
        gantt_img = c_up1.file_uploader("Imagen del Gantt (PNG / JPG)", type=["png", "jpg", "jpeg"], key="up_gantt_img")
        gantt_pdf = c_up2.file_uploader("PDF del Gantt (opcional)", type=["pdf"], key="up_gantt_pdf")

        if st.button("Guardar archivos de Gantt externo", type="primary"):
            if gantt_img is not None:
                for old in glob.glob(os.path.join(GANTT_DIR, "gantt_img.*")):
                    os.remove(old)
                ext = os.path.splitext(gantt_img.name)[1].lower()
                with open(os.path.join(GANTT_DIR, f"gantt_img{ext}"), "wb") as f:
                    f.write(gantt_img.getbuffer())
            if gantt_pdf is not None:
                with open(os.path.join(GANTT_DIR, "gantt_externo.pdf"), "wb") as f:
                    f.write(gantt_pdf.getbuffer())
            st.success("Gantt externo guardado.")
            st.rerun()

        st.divider()
        imgs_guardadas = glob.glob(os.path.join(GANTT_DIR, "gantt_img.*"))
        pdf_guardado = os.path.join(GANTT_DIR, "gantt_externo.pdf")

        c_z, c_d = st.columns([3, 1])
        zoom_gantt = c_z.toggle("Activar zoom interactivo (Plotly)", value=False, key="zoom_gantt")
        if os.path.exists(pdf_guardado):
            with open(pdf_guardado, "rb") as f_pdf:
                c_d.download_button("📄 Descargar PDF", f_pdf.read(), "Diagrama_Gantt_HVO.pdf", "application/pdf")

        if imgs_guardadas:
            ruta_img = imgs_guardadas[0]
            if zoom_gantt:
                img_obj = Image.open(ruta_img)
                fig_gi = px.imshow(np.array(img_obj))
                fig_gi.update_xaxes(showticklabels=False).update_yaxes(showticklabels=False)
                fig_gi.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=540)
                render_chart(style_fig(fig_gi), use_container_width=True)
            else:
                st.image(ruta_img, use_container_width=True)
        elif not os.path.exists(pdf_guardado):
            st.info("Aún no has subido ningún Gantt externo en formato imagen o PDF.")

    with tab_imp:
        st.markdown("Importa tareas desde **Excel (`.xlsx`)**, **CSV (`.csv`)** o **XML de MS Project / GanttProject (`.xml`)**.")
        archivo_datos = st.file_uploader("Seleccionar archivo de cronograma", type=["xlsx", "csv", "xml"], key="up_gantt_data")

        if archivo_datos is not None:
            ext = os.path.splitext(archivo_datos.name)[1].lower()
            df_import = pd.DataFrame()

            if ext == ".xml":
                try:
                    tree = ET.parse(archivo_datos)
                    root = tree.getroot()
                    filas = []
                    for elem in root.iter():
                        if elem.tag.split('}')[-1] == 'Task':
                            datos = {child.tag.split('}')[-1]: (child.text or "").strip() for child in elem}
                            nombre = datos.get('Name', '')
                            ini = datos.get('Start', '')[:10]
                            fin_f = datos.get('Finish', '')[:10]
                            prog = int(float(datos.get('PercentComplete', 0) or 0))
                            if nombre and ini and fin_f:
                                filas.append({
                                    'fase': 'Importado XML',
                                    'tarea': nombre,
                                    'fecha_inicio': ini,
                                    'fecha_fin': fin_f,
                                    'responsable': 'Proyecto HVO',
                                    'progreso': prog
                                })
                    df_import = pd.DataFrame(filas)
                except Exception as e:
                    st.error(f"No se pudo leer el archivo XML: {e}")

            else:
                try:
                    df_raw = pd.read_excel(archivo_datos) if ext == ".xlsx" else pd.read_csv(archivo_datos, sep=None, engine="python")
                    st.write("Vista previa del archivo cargado:")
                    st.dataframe(df_raw.head(5), use_container_width=True)

                    cols = list(df_raw.columns)
                    cols_opt = ["(No usar)"] + cols
                    m1, m2, m3 = st.columns(3)
                    c_tarea = m1.selectbox("Columna de Tarea *", cols)
                    c_ini = m2.selectbox("Columna Fecha Inicio *", cols, index=min(1, len(cols)-1))
                    c_fin = m3.selectbox("Columna Fecha Fin *", cols, index=min(2, len(cols)-1))

                    m4, m5, m6 = st.columns(3)
                    c_fase = m4.selectbox("Columna Fase (opcional)", cols_opt)
                    c_resp = m5.selectbox("Columna Responsable (opcional)", cols_opt)
                    c_prog = m6.selectbox("Columna Progreso % (opcional)", cols_opt)

                    df_import = pd.DataFrame({
                        'fase': df_raw[c_fase].astype(str) if c_fase != "(No usar)" else "General",
                        'tarea': df_raw[c_tarea].astype(str),
                        'fecha_inicio': pd.to_datetime(df_raw[c_ini], dayfirst=True, errors='coerce').dt.strftime('%Y-%m-%d'),
                        'fecha_fin': pd.to_datetime(df_raw[c_fin], dayfirst=True, errors='coerce').dt.strftime('%Y-%m-%d'),
                        'responsable': df_raw[c_resp].astype(str) if c_resp != "(No usar)" else "Equipo TFG",
                        'progreso': pd.to_numeric(df_raw[c_prog], errors='coerce').fillna(0).astype(int) if c_prog != "(No usar)" else 0
                    }).dropna(subset=['fecha_inicio', 'fecha_fin'])
                except Exception as e:
                    st.error(f"Error leyendo el archivo: {e}")

            if not df_import.empty:
                st.markdown("##### Vista previa lista para importar")
                st.dataframe(df_import, use_container_width=True, hide_index=True)
                modo = st.radio("Modo de importación", ["Reemplazar tareas actuales", "Añadir a las existentes"], horizontal=True)
                if st.button("Confirmar importación a SQLite", type="primary"):
                    if modo == "Añadir a las existentes" and not df_gantt.empty:
                        df_base = df_gantt.drop(columns=['id'], errors='ignore')
                        df_final = pd.concat([df_base, df_import], ignore_index=True)
                    else:
                        df_final = df_import.copy()
                    df_final.insert(0, 'id', range(1, len(df_final) + 1))
                    save_data(df_final, 'gantt')
                    st.success(f"Se importaron {len(df_import)} tareas correctamente.")
                    st.rerun()

    with tab_edit:
        st.caption("Usa el formato de fecha `AAAA-MM-DD` (ejemplo: `2027-02-15`).")
        edited_gantt = st.data_editor(
            df_gantt, num_rows="dynamic", use_container_width=True, disabled=["id"],
            column_config={
                "progreso": st.column_config.NumberColumn("Progreso (%)", min_value=0, max_value=100, step=5)
            }
        )
        if st.button("Guardar cambios en Gantt", type="primary"):
            save_data(edited_gantt, 'gantt')
            st.success("Diagrama de Gantt actualizado.")
            st.rerun()

# ==============================================================================
# 7. ANEXOS (INCLUYE EIA RED III Y SEVESO III)
# ==============================================================================
elif choice == "7. Anexos":
    st.subheader("7. Anexos Técnicos y Estudios Complementarios")
    df_anx = load_data('anexos')
    df_imp = load_data('impacto_ambiental')

    tab_idx, tab_em, tab_seveso = st.tabs([
        "📑 Índice",
        "🌱 EIA (RED III)",
        "☢️ SEVESO III"
    ])

    with tab_idx:
        if not df_anx.empty:
            st.dataframe(
                df_anx,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "id": None,
                    "codigo": st.column_config.TextColumn("Código", width="small"),
                    "titulo": st.column_config.TextColumn("Título", width="medium"),
                    "estado": st.column_config.TextColumn("Estado", width="small"),
                    "descripcion": st.column_config.TextColumn("Descripción", width="medium"),
                }
            )
        st.markdown("##### Gestionar Anexos")
        edited_anx = st.data_editor(
            df_anx, num_rows="dynamic", use_container_width=True, disabled=["id"],
            column_config={
                "estado": st.column_config.SelectboxColumn("Estado", options=["Pendiente", "En curso", "Completado"])
            }
        )
        if st.button("Guardar cambios en Anexos", type="primary"):
            save_data(edited_anx, 'anexos')
            st.success("Índice de anexos actualizado.")
            st.rerun()

    with tab_em:
        if not df_imp.empty:
            row = df_imp.iloc[0]
            base = float(row['factor_emision_base'])
            hvo_f = float(row['factor_emision_hvo'])
            evitadas = float(row['emisiones_evitadas_t_co2_anyo'])
            reduccion_pct = (1 - (hvo_f / base)) * 100 if base > 0 else 0

            k1, k2, k3 = st.columns(3)
            with k1:
                with st.container(border=True):
                    st.metric("Emisiones Evitadas", f"{fmt_es(evitadas)} t CO₂/año")
            with k2:
                with st.container(border=True):
                    st.metric("Reducción vs. Fósil", f"{fmt_es(reduccion_pct, 1)} %", "Umbral RED III: 65 %")
            with k3:
                with st.container(border=True):
                    st.metric("Factor Emisión HVO", f"{fmt_es(hvo_f, 1)} g CO₂eq/MJ", f"Base: {fmt_es(base, 1)}")

            col_g, col_c = st.columns(2)
            with col_g:
                fig_gauge = go.Figure(go.Indicator(
                    mode="gauge+number+delta",
                    value=reduccion_pct,
                    delta={'reference': 65, 'suffix': '% vs RED III'},
                    title={'text': "% Reducción GEI"},
                    gauge={
                        'axis': {'range': [0, 100], 'tickcolor': "#CBD5E1" if dark_mode else "#334155"},
                        'bar': {'color': PRIMARY_COLOR},
                        'bgcolor': "rgba(30, 41, 59, 0.8)" if dark_mode else "rgba(226, 232, 240, 0.8)",
                        'threshold': {'line': {'color': "#EF4444", 'width': 4}, 'thickness': 0.75, 'value': 65}
                    }
                ))
                fig_gauge.update_layout(height=350, margin=dict(l=20, r=20, t=55, b=20))
                render_chart(style_fig(fig_gauge), use_container_width=True)
            with col_c:
                fig_ef = px.bar(
                    x=['Diésel Fósil', 'Diésel HVO'],
                    y=[base, hvo_f],
                    text=[fmt_es(base, 1), fmt_es(hvo_f, 1)],
                    color=['Fósil', 'HVO'],
                    color_discrete_map={'Fósil': NEUTRAL_COLOR, 'HVO': PRIMARY_COLOR}
                )
                fig_ef.update_layout(
                    title=dict(text="Factor de Emisión<br>(g CO₂eq/MJ)", x=0.02),
                    showlegend=False,
                    height=350,
                    margin=dict(l=40, r=15, t=60, b=35),
                    xaxis_title="",
                    yaxis_title="g CO₂eq/MJ"
                )
                render_chart(style_fig(fig_ef), use_container_width=True)

            with st.expander("✏️ Editar datos de Impacto Ambiental"):
                edited_imp = st.data_editor(df_imp, num_rows="dynamic", use_container_width=True, disabled=["id"])
                if st.button("Guardar Impacto Ambiental", type="primary"):
                    save_data(edited_imp, 'impacto_ambiental')
                    st.success("Datos de impacto ambiental actualizados.")
                    st.rerun()
        else:
            st.info("La tabla 'impacto_ambiental' está vacía.")

    with tab_seveso:
        c_sl1, c_sl2 = st.columns(2)
        radio_intervencion = c_sl1.slider("Radio Zona de Intervención (m)", 50, 500, 180, step=10)
        radio_alerta = c_sl2.slider("Radio Zona de Alerta (m)", 100, 1000, 420, step=10)

        centro = COORDENADAS['Huelva']
        m_sev = folium.Map(location=centro, zoom_start=14, tiles="OpenStreetMap")
        folium.Circle(location=centro, radius=radio_alerta, color="#F59E0B", fill=True, fill_opacity=0.22, tooltip=f"Zona de Alerta ({radio_alerta} m)").add_to(m_sev)
        folium.Circle(location=centro, radius=radio_intervencion, color="#EF4444", fill=True, fill_opacity=0.38, tooltip=f"Zona de Intervención ({radio_intervencion} m)").add_to(m_sev)
        folium.Marker(location=centro, tooltip="Planta HVO (Centro de Riesgo)", icon=folium.Icon(color="red", icon="warning", prefix="fa")).add_to(m_sev)
        add_satellite_layer(m_sev)
        st_folium(m_sev, use_container_width=True, height=430, returned_objects=[])

# ==============================================================================
# 8. PLANOS
# ==============================================================================
elif choice == "8. Planos":
    st.subheader("8. Documentación Gráfica y Planos")
    df_planos = load_data('planos')

    cubiertas = df_planos['categoria'].nunique() if not df_planos.empty else 0
    k1, k2, k3 = st.columns(3)
    with k1:
        with st.container(border=True):
            st.metric("Categorías con Plano", f"{cubiertas} / {len(CATEGORIAS_PLANOS)}")
    with k2:
        with st.container(border=True):
            st.metric("Total Planos Cargados", len(df_planos))
    with k3:
        with st.container(border=True):
            st.metric("Progreso Documentación", f"{fmt_es((cubiertas/len(CATEGORIAS_PLANOS))*100)} %")

    tab_ver, tab_subir, tab_lista = st.tabs(["🖼️ Visor", "⬆️ Subir", "📋 Índice (13)"])

    with tab_ver:
        cat_sel = st.selectbox("Filtrar por apartado de planos", ["Todas las categorías"] + CATEGORIAS_PLANOS)
        modo_zoom = st.toggle("Activar zoom interactivo (Plotly) para inspeccionar cotas", value=False)

        if df_planos.empty:
            st.info("Todavía no has subido ningún plano. Ve a la pestaña **⬆️ Subir** para añadir el primero.")
        else:
            df_filt = df_planos if cat_sel == "Todas las categorías" else df_planos[df_planos['categoria'] == cat_sel]
            if df_filt.empty:
                st.warning(f"Aún no hay planos cargados en: **{cat_sel}**.")
            else:
                for _, p in df_filt.iterrows():
                    with st.container(border=True):
                        c_info, c_btn = st.columns([4, 1])
                        with c_info:
                            st.markdown(f"#### {p['codigo']} · {p['titulo']}")
                            st.caption(f"Categoría: **{p['categoria']}**")
                            if p['descripcion']:
                                st.write(p['descripcion'])
                        with c_btn:
                            if p['ruta_pdf'] and os.path.exists(p['ruta_pdf']):
                                with open(p['ruta_pdf'], "rb") as f_pdf:
                                    st.download_button(
                                        "📄 PDF",
                                        data=f_pdf.read(),
                                        file_name=os.path.basename(p['ruta_pdf']),
                                        mime="application/pdf",
                                        key=f"pdf_{p['id']}"
                                    )
                            if st.button("🗑️ Eliminar", key=f"del_{p['id']}"):
                                df_nuevo = df_planos[df_planos['id'] != p['id']]
                                save_data(df_nuevo, 'planos')
                                st.rerun()

                        if p['ruta_imagen'] and os.path.exists(p['ruta_imagen']):
                            if modo_zoom:
                                img = Image.open(p['ruta_imagen'])
                                fig_img = px.imshow(np.array(img))
                                fig_img.update_xaxes(showticklabels=False).update_yaxes(showticklabels=False)
                                fig_img.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=540)
                                render_chart(style_fig(fig_img), use_container_width=True, key=f"zoom_{p['id']}")
                            else:
                                st.image(p['ruta_imagen'], use_container_width=True)
                        else:
                            st.warning("Sin imagen de vista previa asociada (solo registro o PDF).")

    with tab_subir:
        with st.form("form_plano", clear_on_submit=True):
            col_f1, col_f2 = st.columns(2)
            categoria = col_f1.selectbox("Apartado del plano", CATEGORIAS_PLANOS)
            codigo = col_f2.text_input("Código UNE (ej. PL-01)", value=f"PL-{len(df_planos)+1:02d}")
            titulo = st.text_input("Título del plano", placeholder="Ej. Diagrama de flujo de proceso (PFD) - Unidad HDO")
            descripcion = st.text_area("Notas técnicas / Escala", placeholder="Ej. Escala 1:100 · Formato A1 · Revisión 01")

            col_u1, col_u2 = st.columns(2)
            img_file = col_u1.file_uploader("Imagen del plano (PNG / JPG)", type=["png", "jpg", "jpeg"])
            pdf_file = col_u2.file_uploader("Archivo PDF original (opcional)", type=["pdf"])

            submitted = st.form_submit_button("Guardar Plano", type="primary")
            if submitted:
                if not titulo:
                    st.error("Introduce un título para el plano.")
                else:
                    ruta_img = ""
                    ruta_pdf = ""
                    prefijo = safe_filename(f"{codigo}_{categoria[:2]}")
                    if img_file is not None:
                        ruta_img = os.path.join(PLANOS_DIR, f"{prefijo}_{safe_filename(img_file.name)}")
                        with open(ruta_img, "wb") as f:
                            f.write(img_file.getbuffer())
                    if pdf_file is not None:
                        ruta_pdf = os.path.join(PLANOS_DIR, f"{prefijo}_{safe_filename(pdf_file.name)}")
                        with open(ruta_pdf, "wb") as f:
                            f.write(pdf_file.getbuffer())

                    with sqlite3.connect(DB_PATH) as conn:
                        conn.execute('''
                            INSERT INTO planos (codigo, categoria, titulo, descripcion, ruta_imagen, ruta_pdf)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', (codigo, categoria, titulo, descripcion, ruta_img, ruta_pdf))
                        conn.commit()
                    st.success(f"Plano '{titulo}' guardado correctamente.")
                    st.rerun()

    with tab_lista:
        resumen = []
        for cat in CATEGORIAS_PLANOS:
            n = int((df_planos['categoria'] == cat).sum()) if not df_planos.empty else 0
            resumen.append({
                "Apartado": cat,
                "Planos": n,
                "Estado": "✅ Cargado" if n > 0 else "⏳ Pendiente"
            })
        st.dataframe(pd.DataFrame(resumen), use_container_width=True, hide_index=True)

# ==============================================================================
# 9. PRESUPUESTO
# ==============================================================================
elif choice == "9. Presupuesto":
    st.subheader("9. Presupuesto: CAPEX y OPEX")
    df_pres = load_data('presupuesto')

    if not df_pres.empty:
        total_capex = df_pres['coste_capex_k_eur'].sum()
        total_opex = df_pres['coste_opex_anual_k_eur'].sum()
        top_eq = df_pres.loc[df_pres['coste_capex_k_eur'].idxmax()]

        k1, k2, k3 = st.columns(3)
        with k1:
            with st.container(border=True):
                st.metric("CAPEX Total Estimado", f"{fmt_es(total_capex / 1000, 2)} M€")
        with k2:
            with st.container(border=True):
                st.metric("OPEX Anual Equipos", f"{fmt_es(total_opex / 1000, 2)} M€/año")
        with k3:
            with st.container(border=True):
                st.metric(
                    "Mayor Partida CAPEX",
                    top_eq['equipo'],
                    f"{fmt_es(top_eq['coste_capex_k_eur'])} k€"
                )

        tab_vis, tab_edit = st.tabs(["📊 Desglose", "✏️ Tabla"])

        with tab_vis:
            col_t, col_b = st.columns(2)
            with col_t:
                fig_tree = px.treemap(
                    df_pres,
                    path=['equipo'],
                    values='coste_capex_k_eur',
                    color='coste_capex_k_eur',
                    color_continuous_scale=SCALE_GREEN
                )
                fig_tree.update_traces(
                    texttemplate="<b>%{label}</b><br>%{value:,.0f} k€ (%{percentRoot:.1%})",
                    hovertemplate="<b>%{label}</b><br>CAPEX: %{value:,.0f} k€<br>Peso: %{percentRoot:.1%}<extra></extra>"
                )
                fig_tree.update_coloraxes(showscale=False)
                fig_tree.update_layout(
                    title=dict(text="Distribución del CAPEX<br>por Unidad (k€)", x=0.02),
                    height=420,
                    margin=dict(l=8, r=8, t=60, b=10)
                )
                render_chart(style_fig(fig_tree), use_container_width=True)

            with col_b:
                df_pres_plot = df_pres.copy()
                df_pres_plot['equipo_corto'] = [acortar(e, 20) for e in df_pres_plot['equipo']]
                fig_comp = go.Figure()
                fig_comp.add_trace(go.Bar(
                    y=df_pres_plot['equipo_corto'],
                    x=df_pres_plot['coste_capex_k_eur'],
                    customdata=df_pres_plot['equipo'],
                    hovertemplate="<b>%{customdata}</b><br>CAPEX: %{x:,.0f} k€<extra></extra>",
                    name="CAPEX (k€)",
                    orientation='h',
                    marker_color=PRIMARY_COLOR
                ))
                fig_comp.add_trace(go.Bar(
                    y=df_pres_plot['equipo_corto'],
                    x=df_pres_plot['coste_opex_anual_k_eur'],
                    customdata=df_pres_plot['equipo'],
                    hovertemplate="<b>%{customdata}</b><br>OPEX anual: %{x:,.0f} k€<extra></extra>",
                    name="OPEX anual (k€)",
                    orientation='h',
                    marker_color=SECONDARY_COLOR
                ))
                fig_comp.update_layout(
                    title=dict(text="Comparativa CAPEX vs.<br>OPEX por Unidad (k€)", x=0.02),
                    barmode="group",
                    height=420,
                    margin=dict(l=10, r=15, t=60, b=60),
                    legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5)
                )
                fig_comp.update_yaxes(automargin=True)
                render_chart(style_fig(fig_comp), use_container_width=True)

        with tab_edit:
            st.dataframe(
                df_pres, use_container_width=True, hide_index=True,
                column_config={
                    "id": None,
                    "equipo": "Unidad / Equipo",
                    "coste_capex_k_eur": st.column_config.NumberColumn("CAPEX", format="%.1f k€"),
                    "coste_opex_anual_k_eur": st.column_config.NumberColumn("OPEX Anual", format="%.1f k€"),
                }
            )
            edited_pres = st.data_editor(df_pres, num_rows="dynamic", use_container_width=True, disabled=["id"])
            if st.button("Guardar cambios en Presupuesto", type="primary"):
                save_data(edited_pres, 'presupuesto')
                st.success("Tabla 'presupuesto' actualizada.")
                st.rerun()
    else:
        st.info("La tabla 'presupuesto' está vacía.")
