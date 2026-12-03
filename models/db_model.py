"""Data source 1: local SQLite database (data/football.db).

The connection is a shared resource (st.cache_resource) and query results are
cached with st.cache_data, so identical queries are served from memory.
"""
import sqlite3

import pandas as pd
import streamlit as st

from common.config import CACHE_TTL, DB_PATH


@st.cache_resource(show_spinner=False)
def get_connection() -> sqlite3.Connection:
    # read-only URI: the app never modifies the database
    return sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)


@st.cache_data(ttl=CACHE_TTL, show_spinner="Querying SQLite database...")
def run_query(sql: str, params: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, get_connection(), params=params)


def database_summary() -> pd.DataFrame:
    return run_query("""
        SELECT t.tournament AS Tournament,
               COUNT(DISTINCT t.match_id) AS Matches,
               COUNT(DISTINCT t.team)     AS Teams,
               (SELECT COUNT(*) FROM players p WHERE p.tournament = t.tournament) AS Players,
               SUM(t.goals_for)           AS Goals,
               ROUND(SUM(t.xg_for), 1)    AS xG
        FROM team_match_stats t GROUP BY t.tournament""")


def team_match_stats(tournament: str) -> pd.DataFrame:
    return run_query("SELECT * FROM team_match_stats WHERE tournament = ? ORDER BY match_date",
                     (tournament,))


def team_summary(tournament: str) -> pd.DataFrame:
    return run_query("""
        SELECT team                                   AS Team,
               COUNT(*)                               AS MP,
               SUM(goals_for > goals_against)         AS W,
               SUM(goals_for = goals_against)         AS D,
               SUM(goals_for < goals_against)         AS L,
               SUM(goals_for)                         AS GF,
               SUM(goals_against)                     AS GA,
               ROUND(SUM(xg_for), 2)                  AS xGF,
               ROUND(SUM(xg_against), 2)              AS xGA,
               ROUND(SUM(xg_for) - SUM(xg_against), 2) AS xGD,
               ROUND(AVG(possession_pct), 1)          AS "Poss %",
               ROUND(100.0 * SUM(passes_completed) / SUM(passes), 1) AS "Pass %"
        FROM team_match_stats WHERE tournament = ?
        GROUP BY team ORDER BY xGD DESC""", (tournament,))


def player_totals(tournament: str) -> pd.DataFrame:
    return run_query("""
        SELECT p.player_id, p.player_name AS Player, p.team AS Team,
               (SELECT s2.position FROM player_match_stats s2
                 WHERE s2.player_id = p.player_id AND s2.tournament = p.tournament
                 GROUP BY s2.position ORDER BY SUM(s2.minutes) DESC LIMIT 1) AS Position,
               COUNT(s.match_id) AS Apps, ROUND(SUM(s.minutes)) AS Minutes,
               SUM(s.goals) AS Goals, SUM(s.assists) AS Assists,
               ROUND(SUM(s.xg), 2) AS xG, ROUND(SUM(s.np_xg), 2) AS npxG,
               SUM(s.shots) AS Shots, SUM(s.shots_on_target) AS SoT,
               SUM(s.key_passes) AS "Key passes", SUM(s.passes) AS Passes,
               SUM(s.passes_completed) AS "Passes cmp",
               SUM(s.progressive_passes) AS "Prog passes",
               SUM(s.dribbles_completed) AS Dribbles, SUM(s.tackles) AS Tackles,
               SUM(s.interceptions) AS Interceptions, SUM(s.pressures) AS Pressures,
               SUM(s.ball_recoveries) AS Recoveries
        FROM players p
        JOIN player_match_stats s ON s.player_id = p.player_id AND s.tournament = p.tournament
        WHERE p.tournament = ?
        GROUP BY p.player_id""", (tournament,))


def position_groups() -> dict:
    df = run_query("SELECT position, position_group FROM position_groups")
    return dict(zip(df.position, df.position_group))


def player_match_log(tournament: str, player_id: int) -> pd.DataFrame:
    return run_query("""
        SELECT s.match_id, t.match_date, t.stage, t.opponent, s.position, s.minutes,
               s.goals, s.assists, ROUND(s.xg, 2) AS xg, s.shots, s.key_passes,
               s.passes, s.passes_completed
        FROM player_match_stats s
        JOIN team_match_stats t ON t.match_id = s.match_id AND t.team = s.team
        WHERE s.tournament = ? AND s.player_id = ?
        ORDER BY t.match_date""", (tournament, int(player_id)))
