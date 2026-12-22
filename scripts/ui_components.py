import streamlit as st


def inject_wfm_dark_css() -> None:
    """Injects responsive dark-mode styling, hides Streamlit toolbar chrome, and styles the fixed branding bar."""
    st.markdown(
        """
        <style>
        /* --- BASE DARK THEME & SPACING --- */
        .stApp {
            background-color: #0b0f19;
            color: #f8fafc;
        }

        /* --- HIDE STREAMLIT SHARE, STAR, EDIT, GITHUB & DEPLOY ICONS (KEEP SIDEBAR TOGGLE) --- */
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        [data-testid="stStatusWidget"],
        .stDeployButton,
        #MainMenu,
        footer {
            display: none !important;
            visibility: hidden !important;
        }
        header[data-testid="stHeader"] {
            background: transparent !important;
        }

        .block-container {
            padding-top: clamp(1rem, 2vh, 1.75rem) !important;
            padding-bottom: clamp(3.5rem, 6vh, 4.5rem) !important;
            max-width: 100% !important;
        }

        /* --- STYLISH ACTION BUTTONS --- */
        div.stButton > button, div.stDownloadButton > button {
            border-radius: 10px !important;
            border: 1px solid #334155 !important;
            background-color: #1e293b !important;
            color: #f1f5f9 !important;
            font-weight: 600 !important;
            transition: transform 0.1s ease, background-color 0.15s ease, border-color 0.15s ease !important;
        }
        div.stButton > button:hover, div.stDownloadButton > button:hover {
            background-color: #334155 !important;
            border-color: #38bdf8 !important;
            color: #ffffff !important;
        }
        div.stButton > button:active, div.stDownloadButton > button:active {
            transform: scale(0.98) !important;
        }

        /* --- METRIC CARDS POLISH --- */
        [data-testid="stMetric"] {
            background: linear-gradient(145deg, #111827, #1e293b);
            border: 1px solid #334155;
            border-radius: 12px;
            padding: 12px 16px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
        }

        /* --- FIXED BOTTOM BRANDING BAR --- */
        .brand-footer {
            position: fixed;
            left: 0;
            bottom: 0;
            width: 100%;
            background: rgba(15, 23, 42, 0.95);
            border-top: 1px solid #1e293b;
            color: #94a3b8;
            text-align: center;
            z-index: 9999;
            backdrop-filter: blur(6px);
            font-size: 0.85rem;
            padding: 7px 16px;
        }
        .brand-footer a {
            color: #38bdf8;
            text-decoration: none;
            font-weight: 600;
            margin: 0 4px;
        }
        .brand-footer a:hover {
            text-decoration: underline;
            color: #7dd3fc;
        }
        .footer-separator {
            color: #475569;
            margin: 0 6px;
        }
        @media (max-width: 640px) {
            .brand-footer {
                font-size: 0.68rem !important;
                padding: 4px 8px !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    """Renders the fixed bottom branding bar with author and contact links."""
    footer_html = """
    <div class="brand-footer">
        <span>🏥 <strong>Healthcare WFM &amp; RTA Command Center</strong> • Built by <strong>T A Srinivas (Srinivasta)</strong> • Tanakala AI Solutions</span>
        <span class="footer-separator">|</span>
        <a href="https://www.linkedin.com/in/srinivas-t-a-557637119/" target="_blank" rel="noopener noreferrer">LinkedIn</a>
        <span class="footer-separator">•</span>
        <a href="https://srinivasta.github.io" target="_blank" rel="noopener noreferrer">Website</a>
        <span class="footer-separator">•</span>
        <a href="mailto:tasrinivass@gmail.com">Email</a>
    </div>
    """
    st.markdown(footer_html, unsafe_allow_html=True)
