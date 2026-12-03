"""Team Analysis page.

Source 1 (SQLite): aggregated team-match stats (xG, shots, possession...).
Source 2 (StatsBomb API): fixtures, scores, stadiums, referees, managers.
"""
import streamlit as st

from common import charts, pdf_report
from common.login import require_login
from common.menu import generarMenu
from common.ui import section, setup_page, toolbar
from controllers import team_controller
from models.api_model import ApiError

setup_page("Team Analysis", "🛡️")
require_login()
tournament = generarMenu("teams")

bar = st.container()
st.title(f"🛡️ Team Analysis — {tournament}")

try:
    table = team_controller.standings(tournament)
    results = team_controller.results(tournament)
except ApiError as e:
    st.error(str(e))
    st.stop()

tab_table, tab_team, tab_results = st.tabs(
    ["📊 Tournament table", "🔎 Team profile", "📅 All results"])

# ---------------- Tournament table ----------------
with tab_table:
    section("Team performance table", "sql")
    st.caption("Stats from SQLite · *Furthest stage* and *Manager* from the API. "
               "Sorted by furthest stage, then xG difference.")
    st.dataframe(
        table, hide_index=True, width="stretch", height=420,
        column_config={
            "xGD": st.column_config.ProgressColumn(
                "xGD", format="%.2f", min_value=float(table.xGD.min()),
                max_value=float(table.xGD.max())),
            "Poss %": st.column_config.NumberColumn(format="%.1f%%"),
            "Pass %": st.column_config.NumberColumn(format="%.1f%%"),
        })
    st.plotly_chart(charts.xg_scatter(table), width="stretch")

# ---------------- Single team ----------------
with tab_team:
    teams = table.Team.sort_values().tolist()
    default = st.session_state.get("team_sel")
    team = st.selectbox("Team", teams, index=teams.index(default) if default in teams else 0)
    st.session_state.team_sel = team
    tm = team_controller.team_matches(tournament, team)
    row = table[table.Team == team].iloc[0]

    c = st.columns(6)
    c[0].metric("Record (W-D-L)", f"{row.W}-{row.D}-{row.L}")
    c[1].metric("Goals", f"{row.GF} : {row.GA}")
    c[2].metric("xG for", f"{row.xGF:.2f}", f"{row.GF - row.xGF:+.2f} vs goals")
    c[3].metric("xG against", f"{row.xGA:.2f}", f"{row.GA - row.xGA:+.2f} vs conceded",
                delta_color="inverse")
    c[4].metric("Possession", f"{row['Poss %']:.1f}%")
    c[5].metric("Furthest stage", row["Furthest stage"])

    st.plotly_chart(charts.team_match_chart(tm, team), width="stretch")
    section("Match log", "sql")
    st.caption("Stats per match from SQLite; stadium, referee and kick-off from the API.")
    log = tm[["match_date", "Kick-off", "stage", "opponent", "venue", "Result",
              "goals_for", "goals_against", "xg_for", "xg_against", "shots_for",
              "shots_against", "possession_pct", "Stadium", "Referee"]].rename(columns={
        "match_date": "Date", "stage": "Stage", "opponent": "Opponent", "venue": "H/A",
        "goals_for": "GF", "goals_against": "GA", "xg_for": "xGF", "xg_against": "xGA",
        "shots_for": "Shots", "shots_against": "Shots ag.", "possession_pct": "Poss %"})
    st.dataframe(log, hide_index=True, width="stretch")

# ---------------- All results ----------------
with tab_results:
    section("Fixtures and results", "api")
    stages = results.Stage.unique().tolist()
    pick = st.multiselect("Stage", stages, default=stages)
    shown = results[results.Stage.isin(pick)]
    st.dataframe(shown[["Date", "Kick-off", "Stage", "Home", "Score", "Away", "Stadium",
                        "Referee", "Home manager", "Away manager"]],
                 hide_index=True, width="stretch", height=460)
    st.caption(f"{len(shown)} matches · scores exclude penalty shoot-outs.")


def build_pdf():
    rep = pdf_report.Report(f"Team Analysis — {tournament}", f"Focus team: {team}",
                            st.session_state.username)
    rep.h2("Team performance table")
    rep.table(table[["Team", "MP", "W", "D", "L", "GF", "GA", "xGF", "xGA", "xGD",
                     "Poss %", "Furthest stage"]], max_rows=32, font_size=6.5)
    rep.figure(pdf_report.mpl_xg_scatter(table))
    rep.add_page()
    rep.h2(f"{team} — profile")
    rep.kpis({"W-D-L": f"{row.W}-{row.D}-{row.L}", "Goals": f"{row.GF}:{row.GA}",
              "xGF": f"{row.xGF:.2f}", "xGA": f"{row.xGA:.2f}",
              "Stage": row["Furthest stage"]})
    rep.figure(pdf_report.mpl_team_matches(tm, team))
    rep.table(log[["Date", "Stage", "Opponent", "Result", "GF", "GA", "xGF", "xGA",
                   "Poss %", "Stadium"]])
    rep.h2("Goals vs xG — all teams")
    rep.figure(pdf_report.mpl_goals_vs_xg(table))
    return rep.output_bytes()


with bar:
    toolbar("teams", build_pdf, f"team_analysis_{team.replace(' ', '_')}.pdf",
            signature=f"{tournament}|{team}")
