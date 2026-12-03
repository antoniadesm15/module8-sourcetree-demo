"""Shared UI helpers: page setup, styling, print and PDF-export buttons."""
import streamlit as st

CSS = """
<style>
.block-container {padding-top: 2rem;}
.menu-active {background:#1E3A8A; color:white; padding:6px 10px; border-radius:6px;
              font-weight:600; margin:2px 0 6px 0;}
div[data-testid="stMetric"] {background:#F1F5F9; border-radius:10px; padding:10px 14px;
                              border-left:4px solid #1E3A8A;}
.source-tag {display:inline-block; font-size:0.75rem; padding:2px 8px; border-radius:10px;
             margin-left:6px; vertical-align:middle;}
.src-sql {background:#DBEAFE; color:#1E3A8A;}
.src-api {background:#DCFCE7; color:#166534;}
/* Print layout: hide everything that is not content */
@media print {
  section[data-testid="stSidebar"], header[data-testid="stHeader"],
  div[data-testid="stToolbar"], .stDownloadButton, .stButton,
  iframe, .no-print {display:none !important;}
  .block-container {padding:0 !important; max-width:100% !important;}
  div[data-testid="stVerticalBlock"] {break-inside: avoid;}
}
</style>
"""


def setup_page(title: str, icon: str = "⚽"):
    st.set_page_config(page_title=title, page_icon=icon, layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)


def source_tag(kind: str) -> str:
    """HTML badge that tells the user which data source a block comes from."""
    if kind == "sql":
        return "<span class='source-tag src-sql'>SQLite</span>"
    return "<span class='source-tag src-api'>StatsBomb API</span>"


def section(title: str, kind: str):
    st.markdown(f"#### {title} {source_tag(kind)}", unsafe_allow_html=True)


def print_button():
    """Button that opens the browser print dialog for the current page."""
    html = """
        <button onclick="window.parent.print()"
          style="width:100%;height:38px;border-radius:8px;border:1px solid #CBD5E1;
                 background:white;font-family:sans-serif;font-size:14px;cursor:pointer;">
          🖨️ Print page
        </button>
        """
    if hasattr(st, "iframe"):          # Streamlit >= 1.52
        st.iframe(html, height=50)
    else:                              # older versions
        import streamlit.components.v1 as components
        components.html(html, height=50)


def pdf_export(key: str, build_fn, file_name: str, signature: str = ""):
    """Two-step PDF export: build on demand, then offer the download.

    build_fn is only executed when the user asks for the report, so
    regular reruns of the page stay fast.
    """
    # a report built for other filters is discarded
    if st.session_state.get(f"pdf_sig_{key}") != signature:
        st.session_state.pop(f"pdf_{key}", None)
    if st.button("📄 Generate PDF", key=f"gen_{key}", width="stretch"):
        with st.spinner("Building PDF report..."):
            st.session_state[f"pdf_{key}"] = build_fn()
            st.session_state[f"pdf_sig_{key}"] = signature
    if st.session_state.get(f"pdf_{key}"):
        st.download_button("⬇️ Download PDF", data=st.session_state[f"pdf_{key}"],
                           file_name=file_name, mime="application/pdf",
                           key=f"dl_{key}", width="stretch", type="primary")


def toolbar(key: str, build_fn, file_name: str, signature: str = ""):
    """Print + PDF buttons aligned at the top right of a page."""
    _, c1, c2 = st.columns([4, 1, 1])
    with c1:
        print_button()
    with c2:
        pdf_export(key, build_fn, file_name, signature)
