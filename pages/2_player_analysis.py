"""Player Analysis page.

Source 1 (SQLite): player totals, per-90 metrics, percentiles, match logs.
Source 2 (StatsBomb API): line-ups (jersey, starter/sub, cards) and live event
data used to draw each player's shot map.
"""
import streamlit as st

from common import charts, pdf_report
from common.login import require_login
from common.menu import generarMenu
from common.ui import section, setup_page, toolbar
from controllers import player_controller as pc
from models.api_model import ApiError

setup_page("Player Analysis", "👟")
require_login()
tournament = generarMenu("players")

bar = st.container()
st.title(f"👟 Player Analysis — {tournament}")

df = pc.players(tournament)

# ---------------- Filters ----------------
with st.expander("🔧 Filters", expanded=True):
    f1, f2, f3 = st.columns([2, 2, 1.4])
    teams = f1.multiselect("Team", sorted(df.Team.unique()), placeholder="All teams")
    groups = f2.multiselect("Position group", ["GK", "DEF", "MID", "FWD"],
                            default=["MID", "FWD"],
                            format_func=lambda g: pc.GROUP_LABEL[g])
    min_minutes = f3.slider("Min. minutes", 0, 600, 180, step=30)
fdf = pc.filter_players(df, teams, groups, min_minutes)
st.caption(f"{len(fdf)} players match the filters.")

tab_rank, tab_profile = st.tabs(["🏆 Rankings & comparison", "🧑 Player profile"])

# ---------------- Rankings ----------------
with tab_rank:
    section("Player table (per 90)", "sql")
    show_cols = ["Player", "Team", "Position", "Apps", "Minutes", "Goals", "Assists", "xG",
                 "npxG", "Goals/90", "npxG/90", "Shots/90", "Key passes/90",
                 "Prog passes/90", "Dribbles/90", "Tackles/90", "Interceptions/90",
                 "Pressures/90", "Pass %"]
    st.dataframe(fdf[show_cols].sort_values("npxG/90", ascending=False),
                 hide_index=True, width="stretch", height=380,
                 column_config={"Pass %": st.column_config.NumberColumn(format="%.1f%%")})

    metric_opts = list(pc.PER90) + ["Goals", "Assists", "xG", "Key passes", "Pass %"]
    c1, c2 = st.columns(2)
    with c1:
        rank_metric = st.selectbox("Ranking metric", metric_opts, index=1)
        st.plotly_chart(charts.top_bar(fdf, rank_metric), width="stretch")
    with c2:
        a, b = st.columns(2)
        x_m = a.selectbox("X axis", metric_opts, index=metric_opts.index("Key passes/90"))
        y_m = b.selectbox("Y axis", metric_opts, index=metric_opts.index("npxG/90"))
        hl = st.session_state.get("player_sel")
        st.plotly_chart(charts.player_scatter(fdf, x_m, y_m, hl), width="stretch")

# ---------------- Player profile ----------------
with tab_profile:
    if fdf.empty:
        st.warning("No players match the filters.")
        st.stop()
    opts = fdf.sort_values("Minutes", ascending=False)
    labels = {r.player_id: f"{r.Player} ({r.Team}, {r.Position})" for r in opts.itertuples()}
    prev = st.session_state.get("player_id_sel")
    ids = list(labels)
    pid = st.selectbox("Player", ids, format_func=labels.get,
                       index=ids.index(prev) if prev in ids else 0)
    st.session_state.player_id_sel = pid
    p = df[df.player_id == pid].iloc[0]
    st.session_state.player_sel = p.Player

    c = st.columns(6)
    c[0].metric("Minutes", int(p.Minutes))
    c[1].metric("Goals", int(p.Goals), f"{p.Goals - p.npxG:+.2f} vs npxG")
    c[2].metric("Assists", int(p.Assists))
    c[3].metric("xG", f"{p.xG:.2f}")
    c[4].metric("Key passes", int(p["Key passes"]))
    c[5].metric("Pass %", f"{p['Pass %']:.1f}%")

    pct, pool_n = pc.percentiles(df, pid, min_minutes)
    left, right = st.columns(2)
    with left:
        section("Percentile radar", "sql")
        st.plotly_chart(charts.radar(pct, p.Player, pc.GROUP_LABEL[p.Group]),
                        width="stretch")
        st.caption(f"Compared with {pool_n} {pc.GROUP_LABEL[p.Group].lower()} "
                   f"with ≥ {min_minutes} minutes in {tournament}.")

    log = pc.match_log(tournament, pid)
    with right:
        section("Shot map from live event data", "api")
        try:
            shots = pc.shots(log.match_id, pid)
            st.plotly_chart(charts.shot_map(shots, p.Player), width="stretch")
            st.caption(f"{len(shots)} shots from {len(log)} matches "
                       "(events downloaded from the API and cached).")
        except ApiError as e:
            shots = None
            st.error(str(e))

    section("Match log", "sql")
    st.caption("Stats per match from SQLite · Jersey / Start / On at / Cards from API line-ups.")
    log_show = log.drop(columns=["match_id"]).rename(columns={
        "match_date": "Date", "stage": "Stage", "opponent": "Opponent",
        "position": "Position", "minutes": "Min", "goals": "G", "assists": "A",
        "xg": "xG", "shots": "Shots", "key_passes": "KP", "passes": "Passes",
        "passes_completed": "Cmp"})
    st.dataframe(log_show, hide_index=True, width="stretch")


def build_pdf():
    rep = pdf_report.Report(f"Player Report — {p.Player}",
                            f"{p.Team} · {p.Position} · {tournament}",
                            st.session_state.username)
    rep.kpis({"Minutes": int(p.Minutes), "Goals": int(p.Goals), "Assists": int(p.Assists),
              "xG": f"{p.xG:.2f}", "Pass %": f"{p['Pass %']:.1f}%"})
    rep.h2("Percentile profile")
    rep.para(f"Percentiles versus {pool_n} {pc.GROUP_LABEL[p.Group].lower()} "
             f"with at least {min_minutes} minutes.")
    rep.table(pct)
    if rep.get_y() > 180:
        rep.add_page()
    y = rep.get_y()
    bottoms = [rep.figure(pdf_report.mpl_radar(pct, p.Player), width=85, x=15, y=y)]
    if shots is not None:
        bottoms.append(rep.figure(pdf_report.mpl_shot_map(shots, p.Player),
                                  width=88, x=107, y=y))
    rep.set_y(max(bottoms) + 4)
    rep.h2("Match log")
    pdf_cols = [c for c in ["Date", "Stage", "Opponent", "Position", "Min", "G", "A", "xG",
                            "Shots", "KP", "Start", "Cards"] if c in log_show.columns]
    rep.table(log_show[pdf_cols])
    rep.add_page()
    rep.h2(f"Ranking — {rank_metric} (current filters)")
    rep.figure(pdf_report.mpl_top_bar(fdf, rank_metric))
    return rep.output_bytes()


with bar:
    toolbar("players", build_pdf, f"player_report_{p.Player.replace(' ', '_')}.pdf",
            signature=f"{tournament}|{pid}|{min_minutes}|{rank_metric}|{teams}|{groups}")
