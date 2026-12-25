import base64
import html
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st


EMERALD = "#10B981"
ICE_BLUE = "#38BDF8"
SLATE = "#64748B"
AMBER = "#FBBF24"
CORAL = "#F87171"
GRID = "#162A3E"

ICONS = {
    "brand_nodes": (
        '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.75" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        '<path d="M4 17 10 7l4 7 6-9" stroke="#10B981"/>'
        '<path d="M4 17h16" stroke="#38BDF8"/>'
        '<circle cx="4" cy="17" r="1.6" fill="#07111F" stroke="#10B981"/>'
        '<circle cx="10" cy="7" r="1.6" fill="#07111F" stroke="#38BDF8"/>'
        '<circle cx="14" cy="14" r="1.6" fill="#07111F" stroke="#10B981"/>'
        '<circle cx="20" cy="5" r="1.6" fill="#07111F" stroke="#38BDF8"/>'
        "</svg>"
    ),
    "prompt": '<path d="M4 5.5h16v11H9l-5 3v-14Z"/><path d="m8 10 2 2-2 2m4 0h4"/>',
    "filter": '<path d="M4 5h16l-6.2 7.1v5.2l-3.6 1.8v-7L4 5Z"/>',
    "model": '<path d="M5 5h14v14H5z"/><path d="M9 5v14m6-14v14M5 10h14m-14 4h14"/>',
    "solver": '<path d="m13 2-8 12h6l-1 8 9-13h-6l1-7Z"/>',
    "shield": '<path d="M12 3 19 6v5c0 4.5-3 7.8-7 10-4-2.2-7-5.5-7-10V6l7-3Z"/><path d="m9 12 2 2 4-4"/>',
    "capital": '<path d="M4 7.5h15a2 2 0 0 1 2 2v9H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h13"/><path d="M16 12h5m-4 0h.01"/>',
    "margin": '<path d="M4 18 10 12l4 3 6-8"/><path d="M14 7h6v6"/>',
    "roi": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><path d="M12 12 19 5"/>',
    "flash": '<path d="m13 2-8 12h6l-1 8 9-13h-6l1-7Z"/>',
    "catalog": '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "export": '<path d="M12 3v12m-5-5 5 5 5-5"/><path d="M5 16v4h14v-4"/>',
    "check": '<path d="m5 12 4 4L19 6"/>',
    "warning": '<path d="m12 3 9 16H3l9-16Z"/><path d="M12 9v4m0 3h.01"/>',
    "error": '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6m0-6-6 6"/>',
    "pending": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
}

_ICON_MATERIAL = {
    "Prompt Parsing": "chat",
    "Catalog Filtering": "filter_alt",
    "PuLP Model Formulation": "schema",
    "Solver Execution": "bolt",
    "Verification & Summary": "verified",
}

_STATUS_MATERIAL = {
    "Done": "check_circle",
    "Optimal": "check_circle",
    "Verified": "check_circle",
    "Pending": "pending",
    "Infeasible": "warning",
    "Warning": "warning",
    "Unavailable": "warning",
    "Skipped": "remove_circle_outline",
    "Error": "error",
    "Missing required fields": "error",
    "No matches": "warning",
}


@st.cache_data(show_spinner=False)
def _cached_image_data_uri(path_text: str, modified_ns: int) -> str:
    image_path = Path(path_text)
    if not image_path.is_file():
        return ""
    suffix = image_path.suffix.lower()
    mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(suffix)
    if mime is None:
        return ""
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _background_data_uri() -> str:
    assets_dir = Path(__file__).parent / "assets"
    candidates = [
        assets_dir / "app_bg.jpg",
        assets_dir / "app_bg.png",
        assets_dir / "app_bg.jpeg",
        assets_dir / "pic.webp",
    ]
    for image_path in candidates:
        if image_path.is_file():
            return _cached_image_data_uri(
                str(image_path.resolve()),
                image_path.stat().st_mtime_ns,
            )
    return ""


def render_icon(name: str, color: str = EMERALD, size: int = 18) -> str:
    if name not in ICONS:
        raise ValueError(f"Unknown AxiomSpend icon: {name}")
    if name == "brand_nodes":
        svg = ICONS[name].replace(
            '<svg ',
            f'<svg width="{size}" height="{size}" ',
            1,
        )
    else:
        svg = (
            f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{html.escape(color, quote=True)}" stroke-width="1.75" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f"{ICONS[name]}</svg>"
        )
    return (
        f'<span style="display:inline-flex;vertical-align:-0.22em;'
        f'margin-right:.38em;width:{size}px;height:{size}px">{svg}</span>'
    )


def apply_executive_theme() -> None:
    image_uri = _background_data_uri()
    fallback = (
        "radial-gradient(ellipse at 12% 0%,rgba(16,185,129,.12),transparent 36%),"
        "radial-gradient(ellipse at 88% 100%,rgba(56,189,248,.08),transparent 34%),"
        "linear-gradient(145deg,#07111F,#064E3B)"
    )
    canvas = (
        f'linear-gradient(180deg,rgba(7,17,31,.58) 0%,rgba(7,17,31,.42) 55%,rgba(6,78,59,.22) 100%),url("{image_uri}")'
        if image_uri
        else fallback
    )
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap');
        :root {{ --navy:#07111F; --glass:rgba(11,23,38,.78); --line:rgba(56,189,248,.16); --ice:#38BDF8; --emerald:#10B981; --mist:#94A3B8; }}
        html,body,[data-testid="stAppViewContainer"] {{ font-family:Inter,"Segoe UI",system-ui,-apple-system,sans-serif; color:#E2E8F0; }}
        [data-testid="stAppViewContainer"] {{ background-image:{canvas}; background-size:cover; background-position:center bottom; background-repeat:no-repeat; background-attachment:fixed; }}
        [data-testid="stMain"] {{ background:transparent; }}
        [data-testid="stHeader"] {{ background:transparent; }}
        #MainMenu,footer {{ visibility:hidden; }}
        h1,h2,h3,h4,.axiom-title {{ font-family:"Space Grotesk","Segoe UI",system-ui,sans-serif; color:#F8FAFC; letter-spacing:-.025em; }}
        p,li,label,[data-testid="stMarkdownContainer"] {{ line-height:1.55; }}
        [data-testid="stCaptionContainer"],.axiom-eyebrow,.axiom-subtitle {{ color:#94A3B8; }}
        [data-testid="stMetric"],[data-testid="stTextArea"] textarea,[data-testid="stTextInput"] input,
        [data-testid="stExpander"],[data-testid="stDataFrame"],[data-testid="stForm"],
        [data-testid="stVerticalBlockBorderWrapper"] > div {{
          background:rgba(11,23,38,.78); backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
          border:1px solid rgba(56,189,248,.16); border-radius:12px;
        }}
        [data-testid="stSidebar"] > div {{ background:rgba(11,23,38,.78); backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px); border-right:1px solid rgba(56,189,248,.16); }}
        [data-testid="stMetric"] {{ padding:14px; border-top:2px solid rgba(16,185,129,.72); }}
        [data-testid="stMetricLabel"] {{ color:#94A3B8; font-size:.78rem; letter-spacing:.03em; }}
        [data-testid="stMetricValue"],[data-testid="stMetricDelta"],[data-testid="stDataFrame"],
        [data-testid="stJson"],.axiom-number {{ font-family:"JetBrains Mono","Cascadia Mono",Consolas,ui-monospace,monospace; font-variant-numeric:tabular-nums; }}
        [data-testid="stMetricValue"] {{ color:#F8FAFC; }}
        [data-testid="stTabs"] [role="tablist"] {{ border-bottom:1px solid rgba(56,189,248,.16); gap:.3rem; }}
        [data-testid="stTabs"] [role="tab"] {{ color:#94A3B8; border-radius:8px 8px 0 0; transition:all .18s ease; }}
        [data-testid="stTabs"] [role="tab"]:hover {{ color:#E2E8F0; background:rgba(56,189,248,.08); }}
        [data-testid="stTabs"] [role="tab"][aria-selected="true"] {{ color:#F8FAFC; background:rgba(16,185,129,.14); box-shadow:inset 0 -2px #10B981; }}
        button[kind="secondary"] {{ background:rgba(11,23,38,.85); border:1px solid rgba(56,189,248,.25); color:#E2E8F0; border-radius:9px; transition:all .18s ease; }}
        button[kind="secondary"]:hover {{ border-color:rgba(16,185,129,.65); box-shadow:0 4px 16px rgba(56,189,248,.1); transform:translateY(-1px); }}
        button[kind="primary"] {{ background:linear-gradient(110deg,#10B981,#047857); border:1px solid rgba(16,185,129,.7); color:#F8FAFC; font-weight:600; border-radius:9px; box-shadow:0 5px 18px rgba(16,185,129,.2); transition:all .18s ease; }}
        button[kind="primary"]:hover {{ box-shadow:0 7px 22px rgba(16,185,129,.3); transform:translateY(-1px); }}
        [data-testid="stTextArea"] textarea,[data-testid="stTextInput"] input {{ background:rgba(7,17,31,.82); border-color:rgba(56,189,248,.22); color:#E2E8F0; }}
        [data-testid="stTextArea"] textarea:focus,[data-testid="stTextInput"] input:focus {{ border-color:#10B981; box-shadow:0 0 0 1px rgba(16,185,129,.45); }}
        [data-testid="stAlert"] {{ background:rgba(11,23,38,.88); border:1px solid rgba(56,189,248,.16); border-left:3px solid #38BDF8; border-radius:9px; color:#E2E8F0; }}
        [data-testid="stAlert"][kind="warning"] {{ border-left-color:#FBBF24; }}
        [data-testid="stAlert"][kind="error"] {{ border-left-color:#F87171; }}
        [data-testid="stAlert"][kind="success"] {{ border-left-color:#10B981; }}
        [data-testid="stSidebar"] [data-testid="stExpander"] {{ margin:.28rem 0; border-color:rgba(56,189,248,.16); }}
        .axiom-pipeline-detail {{ display:flex; align-items:flex-start; color:#94A3B8; font-size:.78rem; line-height:1.45; }}
        .axiom-pipeline-detail svg {{ flex:none; margin-top:.12rem; }}
        [data-testid="stProgress"] [role="progressbar"] > div {{ background:linear-gradient(90deg,#047857,#10B981); }}
        [data-testid="stDataFrame"] {{ color:#E2E8F0; }}
        ::-webkit-scrollbar {{ width:8px; height:8px; }} ::-webkit-scrollbar-thumb {{ background:#263B50; border-radius:8px; }} ::-webkit-scrollbar-track {{ background:#07111F; }}
        .axiom-hero {{ text-align:center; padding:.15rem 0 .45rem; }}
        .axiom-eyebrow {{ display:inline-flex; align-items:center; padding:.3rem .7rem; border:1px solid rgba(56,189,248,.22); border-radius:999px; background:rgba(11,23,38,.5); font-size:.70rem; letter-spacing:.08em; }}
        .axiom-title {{ display:flex; align-items:center; justify-content:center; gap:.3rem; margin:.48rem 0 .18rem; font-size:2.6rem; line-height:1.08; font-weight:700; letter-spacing:-.04em; background:linear-gradient(105deg,#F8FAFC,#10B981,#38BDF8,#F8FAFC); background-size:260% auto; -webkit-background-clip:text; background-clip:text; color:transparent; animation:axiom-enter .7s ease-out both,axiom-shimmer 9s linear infinite; }}
        .axiom-brand svg {{ width:35px; height:35px; }}
        .axiom-subtitle {{ margin:0; font-size:.9rem; }}
        .axiom-rule {{ width:min(28rem,72%); height:1px; margin:1rem auto 1.2rem; background:linear-gradient(90deg,transparent,#10B981 35%,#38BDF8 65%,transparent); box-shadow:0 0 12px rgba(56,189,248,.2); }}
        .axiom-section {{ display:flex; align-items:center; gap:.45rem; margin:.4rem 0 .65rem; color:#F8FAFC; font-family:"Space Grotesk","Segoe UI",system-ui,sans-serif; font-size:1.1rem; font-weight:600; letter-spacing:-.025em; }}
        .axiom-kpi-label {{ display:flex; align-items:center; color:#94A3B8; font-size:.72rem; letter-spacing:.07em; text-transform:uppercase; margin:0 0 .35rem .15rem; }}
        .axiom-footer {{ margin-top:.6rem; padding-top:.7rem; border-top:1px solid rgba(56,189,248,.14); color:#64748B; font-size:.72rem; text-align:center; }}
        @keyframes axiom-enter {{ from {{ opacity:0; transform:translateY(8px); }} to {{ opacity:1; transform:translateY(0); }} }}
        @keyframes axiom-shimmer {{ to {{ background-position:260% center; }} }}
        @media (prefers-reduced-motion:reduce) {{ *,*::before,*::after {{ animation-duration:.01ms!important; animation-iteration-count:1!important; scroll-behavior:auto!important; transition-duration:.01ms!important; }} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero_header() -> None:
    st.markdown(
        '<div class="axiom-hero">'
        f'<div class="axiom-eyebrow">{render_icon("solver", ICE_BLUE, 14)}DECISION INTELLIGENCE · MILP PROCUREMENT</div>'
        f'<h1 class="axiom-title"><span class="axiom-brand">{render_icon("brand_nodes", size=35)}</span>AxiomSpend</h1>'
        '<p class="axiom-subtitle">Autonomous B2B Procurement &amp; Profit-Margin Optimization</p>'
        '<div class="axiom-rule"></div></div>',
        unsafe_allow_html=True,
    )


def render_section_heading(label: str, icon: str = "catalog", color: str = ICE_BLUE) -> None:
    st.markdown(
        f'<div class="axiom-section">{render_icon(icon, color, 20)}<span>{html.escape(label)}</span></div>',
        unsafe_allow_html=True,
    )


def render_metric_label(label: str, icon: str, color: str = EMERALD) -> None:
    st.markdown(
        f'<div class="axiom-kpi-label">{render_icon(icon, color, 15)}{html.escape(label)}</div>',
        unsafe_allow_html=True,
    )


def material_icon_for_step(name: str, status: str) -> str:
    symbol = _STATUS_MATERIAL.get(status, _ICON_MATERIAL.get(name, "circle"))
    return f":material/{symbol}:"


def style_plotly_figure(fig: go.Figure, height: int | None = None) -> go.Figure:
    layout = {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": "Inter, sans-serif", "color": "#E2E8F0"},
        "hoverlabel": {"bgcolor": "#0B1726", "bordercolor": ICE_BLUE, "font": {"color": "#E2E8F0"}},
        "margin": {"t": 40, "b": 30, "l": 20, "r": 20},
        "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0},
    }
    if height is not None:
        layout["height"] = height
    fig.update_layout(**layout)
    fig.update_xaxes(showline=False, zeroline=False, tickfont={"color": "#E2E8F0"})
    fig.update_yaxes(showline=False, zeroline=False, gridcolor=GRID, tickfont={"color": "#E2E8F0"})
    return fig


def render_footer(text: str = "Synthetic B2B benchmark catalog · Deterministic MILP optimization via PuLP") -> None:
    st.markdown(f'<div class="axiom-footer">{html.escape(text)}</div>', unsafe_allow_html=True)
