"""Editorial Dark-Blue Broadcast Cockpit Theme, Layout-Komponenten & Vollbild-Steuerung."""

from __future__ import annotations

import html

import plotly.graph_objects as go
import streamlit as st


def inject_cockpit_theme(cockpit_mode: bool = True) -> None:
    """Injiziert das moderne Dark-Blue-Cockpit-Design (ohne Emojis, Zero-Scroll-optimiert)."""
    top_pad = "0.65rem" if cockpit_mode else "1.2rem"
    bottom_pad = "0.5rem" if cockpit_mode else "1.5rem"
    gap_y = "0.55rem" if cockpit_mode else "0.95rem"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');

        :root {{
            --bg-void: #040710;
            --bg-deep: #091022;
            --bg-surface: rgba(13, 21, 41, 0.78);
            --bg-surface-strong: rgba(15, 24, 46, 0.94);
            --border-subtle: rgba(96, 165, 250, 0.16);
            --border-glow: rgba(56, 189, 248, 0.38);
            --accent-sky: #38BDF8;
            --accent-blue: #3B82F6;
            --accent-emerald: #10B981;
            --accent-rose: #F43F5E;
            --accent-amber: #F59E0B;
            --text-primary: #F8FAFC;
            --text-secondary: #94A3B8;
            --text-muted: #64748B;
        }}

        html, body, [class*="css"] {{
            font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
            color: var(--text-primary);
        }}

        .stApp {{
            background:
                radial-gradient(ellipse 75% 42% at 15% -6%, rgba(37, 99, 235, 0.24) 0%, transparent 65%),
                radial-gradient(ellipse 55% 35% at 88% 4%, rgba(14, 165, 233, 0.14) 0%, transparent 60%),
                linear-gradient(180deg, #070C1A 0%, #040710 100%);
        }}

        /* Streamlit Header-Overlay komplett deaktivieren, damit Top-Leiste & Vollbild 100 % klickbar sind */
        header[data-testid="stHeader"],
        div[data-testid="stToolbar"],
        div[data-testid="stDecoration"] {{
            display: none !important;
            pointer-events: none !important;
            height: 0 !important;
        }}
        .stMainBlockContainer {{
            padding-top: {top_pad} !important;
            padding-bottom: {bottom_pad} !important;
            padding-left: 1.35rem !important;
            padding-right: 1.35rem !important;
            max-width: 100% !important;
        }}
        div[data-testid="stVerticalBlock"] {{
            gap: {gap_y} !important;
        }}
        /* Streamlit setzt standardmaessig margin-bottom: -1rem auf Markdown-Container;
           mit kompaktem Cockpit-Gap wuerde das Text ueber das naechste Element schieben. */
        div[data-testid="stMarkdownContainer"] {{
            margin-bottom: 0 !important;
        }}
        div[data-testid="stMarkdownContainer"] > p:last-child {{
            margin-bottom: 0 !important;
        }}
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, #0A1224 0%, #050914 100%);
            border-right: 1px solid var(--border-subtle);
        }}

        /* Brand & Command Bar */
        .brand-wrap {{
            display: flex;
            align-items: center;
            gap: 0.65rem;
            padding: 0.15rem 0;
        }}
        .brand-mark {{
            width: 30px;
            height: 30px;
            border-radius: 8px;
            background: linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%);
            box-shadow: 0 0 18px rgba(56, 189, 248, 0.35);
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: 'Space Grotesk', sans-serif;
            font-weight: 700;
            font-size: 0.86rem;
            color: #F8FAFC;
            letter-spacing: -0.02em;
            flex-shrink: 0;
        }}
        .brand-title {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.05rem;
            font-weight: 700;
            color: #F8FAFC;
            letter-spacing: -0.02em;
            line-height: 1.1;
        }}
        .brand-sub {{
            font-size: 0.66rem;
            font-weight: 600;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: #60A5FA;
            line-height: 1.15;
        }}

        /* Live Pulse Badge */
        .live-badge {{
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            padding: 0.2rem 0.62rem;
            border-radius: 999px;
            background: rgba(16, 185, 129, 0.14);
            border: 1px solid rgba(16, 185, 129, 0.42);
            color: #6EE7B7;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }}
        .live-dot {{
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #10B981;
            box-shadow: 0 0 8px #10B981;
            animation: pulseDot 1.8s infinite;
        }}
        @keyframes pulseDot {{
            0%, 100% {{ opacity: 1; transform: scale(1); }}
            50% {{ opacity: 0.4; transform: scale(0.82); }}
        }}

        /* Segmented Control (Ebene 1 Hauptnavigation) */
        div[data-testid="stSegmentedControl"] {{
            background: rgba(11, 18, 36, 0.86);
            border: 1px solid var(--border-subtle);
            border-radius: 10px;
            padding: 3px;
        }}
        div[data-testid="stSegmentedControl"] button {{
            font-family: 'Inter', sans-serif !important;
            font-size: 0.76rem !important;
            font-weight: 600 !important;
            color: #94A3B8 !important;
            border-radius: 7px !important;
            padding: 0.34rem 0.48rem !important;
            transition: all 0.15s ease !important;
        }}
        div[data-testid="stSegmentedControl"] button[aria-checked="true"],
        div[data-testid="stSegmentedControl"] button[kind="segmented_controlActive"] {{
            background: linear-gradient(135deg, rgba(37, 99, 235, 0.92), rgba(14, 165, 233, 0.85)) !important;
            color: #FFFFFF !important;
            box-shadow: 0 2px 12px rgba(37, 99, 235, 0.38) !important;
        }}

        /* Pills (Ebene 2 Sub-Navigation) */
        div[data-testid="stPills"] button {{
            font-size: 0.77rem !important;
            font-weight: 600 !important;
            border-radius: 999px !important;
            border: 1px solid rgba(96, 165, 250, 0.22) !important;
            background: rgba(15, 23, 42, 0.72) !important;
            color: #CBD5E1 !important;
            padding: 0.24rem 0.78rem !important;
        }}
        div[data-testid="stPills"] button[aria-checked="true"],
        div[data-testid="stPills"] button[kind="pillsActive"] {{
            background: rgba(56, 189, 248, 0.18) !important;
            border-color: #38BDF8 !important;
            color: #E0F2FE !important;
        }}

        /* Filter Pill Strip */
        .filter-pill-bar {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.36rem;
        }}
        .filter-pill {{
            background: rgba(30, 58, 138, 0.22);
            border: 1px solid rgba(96, 165, 250, 0.24);
            color: #BFDBFE;
            font-size: 0.71rem;
            font-weight: 500;
            padding: 0.16rem 0.56rem;
            border-radius: 999px;
            white-space: nowrap;
        }}

        /* Hero KPI Cards (Custom Glassmorphic) */
        .hero-kpi {{
            background: linear-gradient(155deg, rgba(16, 26, 51, 0.92), rgba(9, 15, 31, 0.96));
            border: 1px solid rgba(96, 165, 250, 0.18);
            border-top: 2px solid var(--kpi-accent, #38BDF8);
            border-radius: 12px;
            padding: 0.72rem 0.92rem;
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.42);
            transition: border-color 0.2s ease, transform 0.2s ease;
            min-height: 92px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }}
        .hero-kpi:hover {{
            border-color: rgba(56, 189, 248, 0.45);
        }}
        .hero-kpi-label {{
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.10em;
            text-transform: uppercase;
            color: #94A3B8;
        }}
        .hero-kpi-value {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: clamp(1.02rem, 1.32vw, 1.34rem);
            font-weight: 700;
            color: #F8FAFC;
            font-variant-numeric: tabular-nums;
            line-height: 1.18;
            margin: 0.16rem 0;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .hero-kpi-sub {{
            font-size: 0.74rem;
            color: #93C5FD;
            font-weight: 500;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}

        /* Bento Panel Header */
        .panel-kicker {{
            font-size: 0.67rem;
            font-weight: 700;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: #38BDF8;
            line-height: 1.25;
            margin-bottom: 0.1rem;
        }}
        .panel-title {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.04rem;
            font-weight: 600;
            color: #F8FAFC;
            line-height: 1.28;
            margin: 0 0 0.15rem 0;
        }}
        .panel-sub {{
            font-size: 0.78rem;
            color: #94A3B8;
            line-height: 1.35;
            margin-bottom: 0.12rem;
        }}

        /* Category Navigation Card */
        .cat-card {{
            background: linear-gradient(145deg, rgba(15, 23, 42, 0.85), rgba(8, 14, 29, 0.94));
            border: 1px solid rgba(96, 165, 250, 0.18);
            border-left: 3px solid var(--cat-accent, #38BDF8);
            border-radius: 10px;
            padding: 0.56rem 0.78rem;
            margin-bottom: 0.25rem;
        }}
        .cat-card-title {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.88rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-bottom: 0.1rem;
        }}
        .cat-card-desc {{
            font-size: 0.74rem;
            color: #94A3B8;
            line-height: 1.28;
        }}

        /* Live Scoreboard Banner */
        .scoreboard-banner {{
            background: linear-gradient(135deg, rgba(18, 32, 66, 0.94) 0%, rgba(9, 15, 32, 0.98) 100%);
            border: 1px solid rgba(56, 189, 248, 0.30);
            border-radius: 12px;
            padding: 0.75rem 1.05rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            box-shadow: 0 10px 28px rgba(2, 6, 23, 0.45);
        }}
        .sb-player {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.15rem;
            font-weight: 700;
            color: #F8FAFC;
        }}
        .sb-score-box {{
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.55rem;
            font-weight: 700;
            color: #38BDF8;
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(56, 189, 248, 0.32);
            border-radius: 8px;
            padding: 0.18rem 0.78rem;
            font-variant-numeric: tabular-nums;
        }}
        .sb-meta {{
            font-size: 0.75rem;
            color: #94A3B8;
        }}

        /* Native Streamlit Metrics & Containers */
        div[data-testid="stMetric"] {{
            background: linear-gradient(155deg, rgba(15, 23, 42, 0.90), rgba(10, 16, 32, 0.95));
            border: 1px solid rgba(96, 165, 250, 0.16);
            border-top: 2px solid #3B82F6;
            border-radius: 10px;
            padding: 0.62rem 0.85rem;
            font-variant-numeric: tabular-nums;
        }}
        div[data-testid="stMetric"] label {{
            color: #94A3B8 !important;
            font-size: 0.69rem !important;
            font-weight: 700 !important;
            text-transform: uppercase;
            letter-spacing: 0.07em;
        }}
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
            font-family: 'Space Grotesk', sans-serif !important;
            color: #F8FAFC !important;
            font-size: 1.28rem !important;
            font-weight: 700 !important;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background: rgba(11, 18, 36, 0.56);
            border: 1px solid rgba(96, 165, 250, 0.15) !important;
            border-radius: 12px !important;
        }}
        div[data-testid="stPopover"] button {{
            border: 1px solid rgba(96, 165, 250, 0.30) !important;
            background: rgba(15, 23, 42, 0.88) !important;
            color: #BAE6FD !important;
            font-size: 0.77rem !important;
            font-weight: 600 !important;
            border-radius: 8px !important;
            padding: 0.28rem 0.72rem !important;
        }}
        div[data-testid="stPopover"] button:hover {{
            border-color: #38BDF8 !important;
            color: #FFFFFF !important;
            background: rgba(30, 58, 138, 0.45) !important;
        }}
        .stButton > button {{
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-size: 0.78rem !important;
            border: 1px solid rgba(96, 165, 250, 0.26) !important;
            background: rgba(15, 23, 42, 0.85) !important;
            color: #E2E8F0 !important;
        }}
        .stButton > button:hover {{
            border-color: #38BDF8 !important;
            color: #FFFFFF !important;
            background: rgba(37, 99, 235, 0.35) !important;
        }}
        .stButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #2563EB, #0284C7) !important;
            border-color: rgba(125, 211, 252, 0.45) !important;
            color: #FFFFFF !important;
        }}
        hr {{
            border-color: rgba(96, 165, 250, 0.12) !important;
            margin: 0.45rem 0 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_fig(fig: go.Figure, height: int = 390) -> go.Figure:
    """Einheitliches dunkles Broadcast-Cockpit-Design fuer alle Plotly-Charts."""
    fig.update_layout(
        template="plotly_dark",
        height=height,
        paper_bgcolor="rgba(11, 18, 36, 0.78)",
        plot_bgcolor="rgba(6, 10, 21, 0.74)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#CBD5E1", "size": 11.5},
        title={"font": {"family": "Space Grotesk, Inter, sans-serif", "size": 13.5, "color": "#F8FAFC"}, "x": 0.015},
        margin={"l": 14, "r": 14, "t": 40, "b": 18},
        xaxis={
            "gridcolor": "rgba(148, 163, 184, 0.08)",
            "zerolinecolor": "rgba(148, 163, 184, 0.24)",
            "linecolor": "rgba(148, 163, 184, 0.14)",
        },
        yaxis={
            "gridcolor": "rgba(148, 163, 184, 0.08)",
            "zerolinecolor": "rgba(148, 163, 184, 0.24)",
            "linecolor": "rgba(148, 163, 184, 0.14)",
        },
        legend={
            "bgcolor": "rgba(11, 18, 34, 0.72)",
            "bordercolor": "rgba(96, 165, 250, 0.18)",
            "borderwidth": 1,
            "font": {"size": 10.5},
        },
        hoverlabel={
            "bgcolor": "#0B1326",
            "bordercolor": "#38BDF8",
            "font": {"color": "#F8FAFC", "size": 12},
        },
    )
    return fig


def render_hero_kpi(label: str, value: str, sub: str, accent: str = "#38BDF8") -> None:
    """Rendert eine kompakte Glassmorphism-Hero-KPI-Karte fuer die Command-Center-Leiste."""
    st.markdown(
        f"""
        <div class="hero-kpi" style="--kpi-accent: {accent};">
            <div class="hero-kpi-label">{html.escape(label)}</div>
            <div class="hero-kpi-value" title="{html.escape(value)}">{html.escape(value)}</div>
            <div class="hero-kpi-sub" title="{html.escape(sub)}">{html.escape(sub)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_subview_header(kicker: str, title: str, subtitle: str, explain_md: str) -> None:
    """Kompakter Subview-Header mit integriertem Explain-Popover (spart vertikalen Platz)."""
    c_txt, c_exp = st.columns([6.5, 1.0], vertical_alignment="center")
    with c_txt:
        st.markdown(
            f'<div class="panel-kicker">{html.escape(kicker)}</div>'
            f'<div class="panel-title">{html.escape(title)}</div>'
            f'<div class="panel-sub">{html.escape(subtitle)}</div>',
            unsafe_allow_html=True,
        )
    with c_exp, st.popover("Explain", width="stretch"):
        st.markdown(explain_md)


def render_fullscreen_button() -> None:
    """Echter Browser-Vollbild-Button via Document-Event-Delegation (DOMPurify-sicher & Rerun-stabil)."""
    st.html(
        """
        <style>
            .agy-fs-btn {
                width: 100%;
                height: 38px;
                display: inline-flex;
                align-items: center;
                justify-content: center;
                gap: 7px;
                border-radius: 8px;
                border: 1px solid rgba(56, 189, 248, 0.42);
                background: linear-gradient(135deg, rgba(15, 27, 56, 0.94), rgba(12, 22, 44, 0.98));
                color: #E0F2FE;
                font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
                font-size: 0.80rem;
                font-weight: 600;
                letter-spacing: 0.01em;
                cursor: pointer;
                transition: all 0.16s ease;
                box-sizing: border-box;
                position: relative;
                z-index: 50;
            }
            .agy-fs-btn:hover {
                border-color: #38BDF8;
                background: linear-gradient(135deg, rgba(37, 99, 235, 0.50), rgba(14, 165, 233, 0.38));
                color: #FFFFFF;
                box-shadow: 0 0 14px rgba(56, 189, 248, 0.32);
            }
            .agy-fs-btn.active {
                border-color: #10B981;
                color: #A7F3D0;
                background: rgba(16, 185, 129, 0.20);
            }
            /* Fallback-Vollbild-Modus fuer VS Code Simple Browser (falls Iframe-Fullscreen blockiert ist) */
            body.agy-pseudo-fs section[data-testid="stSidebar"] {
                display: none !important;
            }
            body.agy-pseudo-fs .stMainBlockContainer {
                padding-top: 0.35rem !important;
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-bottom: 0.35rem !important;
                max-width: 100vw !important;
            }
            .agy-fs-btn svg {
                width: 14px;
                height: 14px;
                stroke: currentColor;
                fill: none;
                stroke-width: 2;
                stroke-linecap: round;
                stroke-linejoin: round;
                pointer-events: none;
            }
        </style>
        <button id="agy-fs-btn" class="agy-fs-btn" type="button" title="Browser-Vollbild / VS Code Theater-Modus umschalten (ESC beendet)">
            <svg viewBox="0 0 24 24">
                <path d="M8 3H5a2 2 0 0 0-2 2v3m18 0V5a2 2 0 0 0-2-2h-3m0 18h3a2 2 0 0 0 2-2v-3M3 16v3a2 2 0 0 0 2 2h3"/>
            </svg>
            <span id="agy-fs-label">Vollbild</span>
        </button>
        <script>
            (function() {
                function isAnyFs() {
                    return Boolean(
                        document.fullscreenElement ||
                        document.webkitFullscreenElement ||
                        document.body.classList.contains('agy-pseudo-fs')
                    );
                }

                function syncFsBtn() {
                    const btn = document.getElementById('agy-fs-btn');
                    const lbl = document.getElementById('agy-fs-label');
                    if (!btn || !lbl) return;
                    const active = isAnyFs();
                    lbl.textContent = active ? 'Beenden' : 'Vollbild';
                    btn.classList.toggle('active', active);
                }

                if (!window.__agyFsDelegated) {
                    window.__agyFsDelegated = true;
                    document.addEventListener('click', async function(ev) {
                        const target = ev.target;
                        const btn = target && target.closest ? target.closest('#agy-fs-btn') : null;
                        if (!btn) return;
                        ev.preventDefault();
                        const el = document.documentElement;
                        if (isAnyFs()) {
                            document.body.classList.remove('agy-pseudo-fs');
                            try {
                                if (document.fullscreenElement && document.exitFullscreen) {
                                    await document.exitFullscreen();
                                } else if (document.webkitFullscreenElement && document.webkitExitFullscreen) {
                                    document.webkitExitFullscreen();
                                }
                            } catch (e) {}
                        } else {
                            let nativeOk = false;
                            try {
                                if (el.requestFullscreen) {
                                    await el.requestFullscreen();
                                    nativeOk = Boolean(document.fullscreenElement);
                                } else if (el.webkitRequestFullscreen) {
                                    el.webkitRequestFullscreen();
                                    nativeOk = Boolean(document.webkitFullscreenElement);
                                }
                            } catch (e) {
                                nativeOk = false;
                            }
                            if (!nativeOk) {
                                document.body.classList.add('agy-pseudo-fs');
                            }
                        }
                        syncFsBtn();
                    });
                    document.addEventListener('keydown', function(ev) {
                        if (ev.key === 'Escape' && document.body.classList.contains('agy-pseudo-fs')) {
                            document.body.classList.remove('agy-pseudo-fs');
                            syncFsBtn();
                        }
                    });
                    document.addEventListener('fullscreenchange', syncFsBtn);
                    document.addEventListener('webkitfullscreenchange', syncFsBtn);
                }
                syncFsBtn();
            })();
        </script>
        """,
        unsafe_allow_javascript=True,
    )
