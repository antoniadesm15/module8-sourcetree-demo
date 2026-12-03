"""Custom sidebar menu (pattern from Module 8, section 6.4: generarMenu).

The default multipage list is hidden in .streamlit/config.toml, so this is the
only navigation element. It also holds the global tournament filter, stored in
st.session_state so every page reads the same selection.
"""
import streamlit as st

from common.config import APP_TITLE, DEFAULT_TOURNAMENT, TOURNAMENTS
from common.login import logout

PAGES = {
    "home": ("home.py", "Home", "🏠"),
    "teams": ("pages/1_team_analysis.py", "Team Analysis", "🛡️"),
    "players": ("pages/2_player_analysis.py", "Player Analysis", "👟"),
}


def _sync_tournament():
    st.session_state.tournament = st.session_state._tournament_widget


def generarMenu(current: str):
    st.session_state.setdefault("tournament", DEFAULT_TOURNAMENT)
    with st.sidebar:
        st.markdown(f"### ⚽ {APP_TITLE}")
        st.caption(f"👤 **{st.session_state.username}** · since {st.session_state.login_time}")
        st.divider()

        st.markdown("**Navigation**")
        for key, (path, label, icon) in PAGES.items():
            if key == current:
                st.markdown(f"<div class='menu-active'>{icon}&nbsp; {label}</div>",
                            unsafe_allow_html=True)
            else:
                st.page_link(path, label=label, icon=icon)
        st.divider()

        st.markdown("**Global filter**")
        options = list(TOURNAMENTS)
        st.selectbox("Tournament", options,
                     index=options.index(st.session_state.tournament),
                     key="_tournament_widget", on_change=_sync_tournament)
        st.divider()

        if st.button("🔄 Refresh data", help="Clear the cache and reload all sources",
                     width="stretch"):
            st.cache_data.clear()
            st.toast("Cache cleared — data reloaded from source.")
        if st.button("🚪 Log out", width="stretch"):
            logout()
        st.caption("Data: StatsBomb Open Data (SQLite + live HTTP API)")
    return st.session_state.tournament
