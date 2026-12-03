"""Data source 2: StatsBomb Open Data HTTP API (live JSON over HTTPS).

Every endpoint is wrapped in st.cache_data with a TTL, so a match's events
(3-4 MB of JSON) are downloaded once and then served from cache.
"""
import pandas as pd
import requests
import streamlit as st

from common.config import CACHE_TTL, STATSBOMB_BASE_URL

session = requests.Session()


class ApiError(RuntimeError):
    pass


@st.cache_data(ttl=CACHE_TTL, show_spinner="Calling StatsBomb API...")
def fetch_json(endpoint: str):
    url = f"{STATSBOMB_BASE_URL}/{endpoint}"
    try:
        r = session.get(url, timeout=30)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as exc:
        raise ApiError(f"Could not reach the StatsBomb API ({url}): {exc}") from exc


def get_competitions() -> pd.DataFrame:
    df = pd.json_normalize(fetch_json("competitions.json"))
    return df[["competition_id", "season_id", "competition_name", "season_name",
               "country_name", "competition_gender", "match_updated"]]


def get_matches(competition_id: int, season_id: int) -> pd.DataFrame:
    raw = fetch_json(f"matches/{competition_id}/{season_id}.json")
    rows = []
    for m in raw:
        home_mgr = (m["home_team"].get("managers") or [{}])[0]
        away_mgr = (m["away_team"].get("managers") or [{}])[0]
        rows.append({
            "match_id": m["match_id"],
            "Date": m["match_date"],
            "Kick-off": (m.get("kick_off") or "")[:5],
            "Stage": m["competition_stage"]["name"],
            "Home": m["home_team"]["home_team_name"],
            "Score": f'{m["home_score"]} - {m["away_score"]}',
            "Away": m["away_team"]["away_team_name"],
            "home_score": m["home_score"],
            "away_score": m["away_score"],
            "Stadium": (m.get("stadium") or {}).get("name", ""),
            "Referee": (m.get("referee") or {}).get("name", ""),
            "Home manager": home_mgr.get("nickname") or home_mgr.get("name", ""),
            "Away manager": away_mgr.get("nickname") or away_mgr.get("name", ""),
        })
    return pd.DataFrame(rows).sort_values(["Date", "Kick-off"]).reset_index(drop=True)


def get_lineups(match_id: int) -> list:
    return fetch_json(f"lineups/{match_id}.json")


def get_events(match_id: int) -> list:
    return fetch_json(f"events/{match_id}.json")


def get_player_shots(match_ids: list[int], player_id: int) -> pd.DataFrame:
    """All shots by one player across several matches (penalty shoot-outs excluded)."""
    rows = []
    for mid in match_ids:
        for e in get_events(int(mid)):
            if (e["type"]["name"] == "Shot" and e.get("player", {}).get("id") == player_id
                    and e["period"] < 5):
                rows.append({
                    "match_id": mid, "minute": e["minute"],
                    "x": e["location"][0], "y": e["location"][1],
                    "xg": e["shot"].get("statsbomb_xg", 0),
                    "outcome": e["shot"]["outcome"]["name"],
                    "body_part": e["shot"]["body_part"]["name"],
                    "type": e["shot"]["type"]["name"],
                })
    return pd.DataFrame(rows)


def get_player_lineup_info(match_ids: list[int], player_id: int) -> pd.DataFrame:
    """Jersey, starting role and cards for a player, read from the lineups endpoint."""
    rows = []
    for mid in match_ids:
        for team in get_lineups(int(mid)):
            for p in team["lineup"]:
                if p["player_id"] == player_id and p["positions"]:
                    first = p["positions"][0]
                    rows.append({
                        "match_id": mid,
                        "Jersey": p["jersey_number"],
                        "Start": "Starter" if first["start_reason"] == "Starting XI" else "Sub",
                        "On at": first["from"],
                        "Cards": ", ".join(c["card_type"] for c in p["cards"]) or "-",
                    })
    return pd.DataFrame(rows)
