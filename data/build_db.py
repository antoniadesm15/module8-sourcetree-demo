"""
ETL script: builds the local SQLite database (data/football.db) from
StatsBomb Open Data (https://github.com/statsbomb/open-data).

It is run ONCE, offline, before deploying the app. The resulting database is
the app's first data source (local SQL). The app's second data source is the
live StatsBomb HTTP endpoint, queried at run time (see models/api_model.py).

Usage:
    python data/build_db.py
"""
import json
import sqlite3
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
TOURNAMENTS = [
    # (competition_id, season_id, label)
    (55, 282, "UEFA Euro 2024"),
    (43, 106, "FIFA World Cup 2022"),
]
DB_PATH = Path(__file__).parent / "football.db"

POSITION_GROUP = {
    "Goalkeeper": "GK",
}
for p in ["Right Back", "Left Back", "Right Center Back", "Left Center Back",
          "Center Back", "Right Wing Back", "Left Wing Back"]:
    POSITION_GROUP[p] = "DEF"
for p in ["Right Defensive Midfield", "Left Defensive Midfield",
          "Center Defensive Midfield", "Right Center Midfield",
          "Left Center Midfield", "Center Midfield", "Right Midfield",
          "Left Midfield", "Right Attacking Midfield", "Left Attacking Midfield",
          "Center Attacking Midfield"]:
    POSITION_GROUP[p] = "MID"
for p in ["Right Wing", "Left Wing", "Right Center Forward",
          "Left Center Forward", "Center Forward", "Secondary Striker"]:
    POSITION_GROUP[p] = "FWD"


def get_json(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def process_match(match, label):
    mid = match["match_id"]
    events = get_json(f"{BASE}/events/{mid}.json")
    lineups = get_json(f"{BASE}/lineups/{mid}.json")

    # --- Minutes played, computed from the event stream ---------------------
    # (the lineup "positions" clocks are inconsistent in extra-time matches)
    period_start = {1: 0, 2: 45, 3: 90, 4: 105}
    period_len = {}
    for per in period_start:
        ts = [e["minute"] + e["second"] / 60 for e in events if e["period"] == per]
        if ts:
            period_len[per] = max(ts) - period_start[per]
    total = sum(period_len.values())

    def elapsed(e):
        before = sum(v for k, v in period_len.items() if k < e["period"])
        return before + e["minute"] + e["second"] / 60 - period_start[e["period"]]

    on, off, pos_counter = {}, {}, defaultdict(Counter)
    for e in events:
        if e["period"] == 5:
            continue
        t = e["type"]["name"]
        if t == "Starting XI":
            for p in e["tactics"]["lineup"]:
                on[p["player"]["id"]] = 0.0
        elif t == "Substitution":
            off[e["player"]["id"]] = elapsed(e)
            on[e["substitution"]["replacement"]["id"]] = elapsed(e)
        elif t in ("Foul Committed", "Bad Behaviour"):
            card = (e.get("foul_committed") or e.get("bad_behaviour") or {}).get("card", {})
            if card.get("name") in ("Red Card", "Second Yellow"):
                off[e["player"]["id"]] = elapsed(e)
        if "player" in e and "position" in e:
            pos_counter[e["player"]["id"]][e["position"]["name"]] += 1

    players, pms = {}, {}
    for team in lineups:
        for p in team["lineup"]:
            pid = p["player_id"]
            if pid not in on:
                continue  # unused substitute
            mins = max(off.get(pid, total) - on[pid], 0)
            position = (pos_counter[pid].most_common(1)[0][0] if pos_counter[pid]
                        else p["positions"][0]["position"])
            players[pid] = {
                "player_id": pid,
                "player_name": p["player_nickname"] or p["player_name"],
                "full_name": p["player_name"],
                "team": team["team_name"],
                "jersey": p["jersey_number"],
            }
            pms[pid] = defaultdict(float, {
                "match_id": mid, "player_id": pid,
                "team": team["team_name"], "tournament": label,
                "minutes": round(mins, 1), "position": position,
            })

    team_stats = defaultdict(lambda: defaultdict(float))
    for e in events:
        if e["period"] == 5:
            continue
        t = e["type"]["name"]
        team = e["team"]["name"]
        pid = e.get("player", {}).get("id")
        s = pms.get(pid)
        ts = team_stats[team]
        if t == "Shot":
            xg = e["shot"].get("statsbomb_xg", 0) or 0
            goal = e["shot"]["outcome"]["name"] == "Goal"
            pen = e["shot"]["type"]["name"] == "Penalty"
            ts["shots"] += 1; ts["xg"] += xg; ts["goals_from_shots"] += goal
            if s is not None:
                s["shots"] += 1; s["goals"] += goal; s["xg"] += xg
                s["np_xg"] += 0 if pen else xg
                s["shots_on_target"] += e["shot"]["outcome"]["name"] in ("Goal", "Saved", "Saved To Post")
        elif t == "Pass":
            ok = "outcome" not in e["pass"]
            ts["passes"] += 1; ts["passes_completed"] += ok
            if s is not None:
                s["passes"] += 1; s["passes_completed"] += ok
                s["key_passes"] += bool(e["pass"].get("shot_assist") or e["pass"].get("goal_assist"))
                s["assists"] += bool(e["pass"].get("goal_assist"))
                # progressive pass: moves ball >= 25% closer to goal (x axis, pitch 120)
                sx, ex = e["location"][0], e["pass"]["end_location"][0]
                if ok and (120 - ex) <= 0.75 * (120 - sx) and ex > 60:
                    s["progressive_passes"] += 1
        elif t == "Dribble" and s is not None:
            s["dribbles"] += 1
            s["dribbles_completed"] += e["dribble"]["outcome"]["name"] == "Complete"
        elif t == "Duel" and s is not None and e["duel"]["type"]["name"] == "Tackle":
            s["tackles"] += 1
        elif t == "Interception" and s is not None:
            s["interceptions"] += 1
        elif t == "Pressure" and s is not None:
            s["pressures"] += 1
        elif t == "Ball Recovery" and s is not None:
            s["ball_recoveries"] += 1

    # team-match rows
    home, away = match["home_team"]["home_team_name"], match["away_team"]["away_team_name"]
    tm_rows = []
    for team, opp, gf, ga in [(home, away, match["home_score"], match["away_score"]),
                              (away, home, match["away_score"], match["home_score"])]:
        a, b = team_stats[team], team_stats[opp]
        tot_pass = a["passes"] + b["passes"]
        tm_rows.append({
            "match_id": mid, "tournament": label, "match_date": match["match_date"],
            "stage": match["competition_stage"]["name"], "team": team,
            "opponent": opp, "venue": "Home" if team == home else "Away",
            "goals_for": gf, "goals_against": ga,
            "xg_for": round(a["xg"], 3), "xg_against": round(b["xg"], 3),
            "shots_for": int(a["shots"]), "shots_against": int(b["shots"]),
            "passes": int(a["passes"]), "passes_completed": int(a["passes_completed"]),
            "possession_pct": round(100 * a["passes"] / tot_pass, 1) if tot_pass else None,
        })
    return list(players.values()), [dict(v) for v in pms.values()], tm_rows


def main():
    all_players, all_pms, all_tm = {}, [], []
    for comp, season, label in TOURNAMENTS:
        matches = get_json(f"{BASE}/matches/{comp}/{season}.json")
        print(f"{label}: {len(matches)} matches")
        with ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(lambda m: process_match(m, label), matches))
        for players, pms, tm in results:
            for p in players:
                all_players[(p["player_id"], label)] = {**p, "tournament": label}
            all_pms.extend(pms)
            all_tm.extend(tm)

    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE players (
        player_id INTEGER, tournament TEXT, player_name TEXT, full_name TEXT,
        team TEXT, jersey INTEGER, PRIMARY KEY (player_id, tournament));
    CREATE TABLE player_match_stats (
        match_id INTEGER, player_id INTEGER, tournament TEXT, team TEXT,
        position TEXT, minutes REAL, shots INTEGER, shots_on_target INTEGER,
        goals INTEGER, xg REAL, np_xg REAL, passes INTEGER, passes_completed INTEGER,
        key_passes INTEGER, assists INTEGER, progressive_passes INTEGER,
        dribbles INTEGER, dribbles_completed INTEGER, tackles INTEGER,
        interceptions INTEGER, pressures INTEGER, ball_recoveries INTEGER,
        PRIMARY KEY (match_id, player_id));
    CREATE TABLE team_match_stats (
        match_id INTEGER, tournament TEXT, match_date TEXT, stage TEXT, team TEXT,
        opponent TEXT, venue TEXT, goals_for INTEGER, goals_against INTEGER,
        xg_for REAL, xg_against REAL, shots_for INTEGER, shots_against INTEGER,
        passes INTEGER, passes_completed INTEGER, possession_pct REAL,
        PRIMARY KEY (match_id, team));
    CREATE TABLE position_groups (position TEXT PRIMARY KEY, position_group TEXT);
    """)
    cur.executemany("INSERT INTO players VALUES (:player_id,:tournament,:player_name,:full_name,:team,:jersey)",
                    all_players.values())
    cols = ["match_id", "player_id", "tournament", "team", "position", "minutes", "shots",
            "shots_on_target", "goals", "xg", "np_xg", "passes", "passes_completed",
            "key_passes", "assists", "progressive_passes", "dribbles", "dribbles_completed",
            "tackles", "interceptions", "pressures", "ball_recoveries"]
    cur.executemany(f"INSERT INTO player_match_stats VALUES ({','.join('?' * len(cols))})",
                    [[r.get(c, 0) for c in cols] for r in all_pms])
    tcols = ["match_id", "tournament", "match_date", "stage", "team", "opponent", "venue",
             "goals_for", "goals_against", "xg_for", "xg_against", "shots_for",
             "shots_against", "passes", "passes_completed", "possession_pct"]
    cur.executemany(f"INSERT INTO team_match_stats VALUES ({','.join('?' * len(tcols))})",
                    [[r[c] for c in tcols] for r in all_tm])
    cur.executemany("INSERT INTO position_groups VALUES (?,?)", POSITION_GROUP.items())
    con.commit()
    for t in ["players", "player_match_stats", "team_match_stats", "position_groups"]:
        print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
    con.close()
    print("Saved", DB_PATH)


if __name__ == "__main__":
    main()
