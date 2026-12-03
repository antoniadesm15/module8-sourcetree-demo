"""Entry point: login screen + overview dashboard.

Run with:  streamlit run home.py
"""
import streamlit as st

from common import charts, pdf_report
from common.config import TOURNAMENTS
from common.login import require_login
from common.menu import generarMenu
from common.ui import section, setup_page, toolbar
from controllers import team_controller
from models import api_model, db_model
from models.api_model import ApiError

setup_page("Tournament Scouting Hub")
require_login()
tournament = generarMenu("home")

bar = st.container()  # filled at the end with Print / PDF buttons
st.title("🏠 Tournament Scouting Hub")
st.write(f"Welcome, **{st.session_state.username}**. This hub combines a local "
         "**SQLite** database of player and team stats with live calls to the "
         "**StatsBomb Open Data API** for fixtures, line-ups and event data. "
         "Use the sidebar to switch page or tournament.")

# ---- KPIs (SQLite) ----
k = team_controller.kpis(tournament)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Matches", k["matches"])
c2.metric("Teams", k["teams"])
c3.metric("Goals per match", f"{k['goals_pm']:.2f}")
c4.metric("xG per match", f"{k['xg_pm']:.2f}")

left, right = st.columns(2)
with left:
    section("Local database contents", "sql")
    summary = db_model.database_summary()
    st.dataframe(summary, hide_index=True, width="stretch")
    st.caption("Built offline by `data/build_db.py` from StatsBomb event data "
               "(players, player-match and team-match tables).")

with right:
    section("Competitions available in the API", "api")
    try:
        comps = api_model.get_competitions()
        ours = comps[comps.apply(lambda r: (r.competition_id, r.season_id)
                                 in TOURNAMENTS.values(), axis=1)]
        st.dataframe(comps.drop(columns=["competition_id", "season_id"]),
                     hide_index=True, width="stretch", height=260)
        st.caption(f"{len(comps)} competition-seasons published · "
                   f"{len(ours)} loaded into this app.")
    except ApiError as e:
        comps = None
        st.error(str(e))

# ---- Latest results (API) + chart (SQLite) ----
section(f"{tournament} — knockout results", "api")
try:
    res = team_controller.results(tournament)
    ko = res[res.Stage != "Group Stage"].sort_values("Date", ascending=False)
    st.dataframe(ko[["Date", "Stage", "Home", "Score", "Away", "Stadium", "Referee"]],
                 hide_index=True, width="stretch")
except ApiError as e:
    ko = None
    st.error(str(e))

section(f"{tournament} — goals vs xG by team", "sql")
standings_sql = db_model.team_summary(tournament)
st.plotly_chart(charts.goals_vs_xg(standings_sql), width="stretch")


def build_pdf():
    rep = pdf_report.Report(f"Overview — {tournament}", "Tournament Scouting Hub",
                            st.session_state.username)
    rep.kpis({"Matches": k["matches"], "Teams": k["teams"],
              "Goals/match": f"{k['goals_pm']:.2f}", "xG/match": f"{k['xg_pm']:.2f}"})
    rep.h2("Local database contents (SQLite)")
    rep.table(summary)
    if ko is not None:
        rep.h2("Knockout results (StatsBomb API)")
        rep.table(ko[["Date", "Stage", "Home", "Score", "Away", "Stadium"]])
    rep.h2("Goals vs xG (SQLite)")
    rep.figure(pdf_report.mpl_goals_vs_xg(standings_sql))
    return rep.output_bytes()


with bar:
    toolbar("home", build_pdf, f"overview_{tournament.replace(' ', '_')}.pdf",
            signature=tournament)
