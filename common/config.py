"""Central configuration.

Values are read from the .env file (local development) and, if not present,
from st.secrets (Streamlit Community Cloud), so no key is hard-coded in pages.
"""
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def get_setting(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value:
        return value
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:  # no secrets.toml available
        pass
    return default


APP_TITLE = "Tournament Scouting Hub"
STATSBOMB_BASE_URL = get_setting(
    "STATSBOMB_BASE_URL",
    "https://raw.githubusercontent.com/statsbomb/open-data/master/data")
DB_PATH = ROOT / get_setting("DB_PATH", "data/football.db")
# 30 min default: knockout fixtures and line-ups change during a live tournament.
# Guard: a TTL below 60 s would hammer the StatsBomb API on every rerun.
CACHE_TTL = max(60, int(get_setting("CACHE_TTL_SECONDS", "1800")))

# Tournaments available in both data sources: label -> (competition_id, season_id)
TOURNAMENTS = {
    "UEFA Euro 2024": (55, 282),
    "FIFA World Cup 2022": (43, 106),
}
DEFAULT_TOURNAMENT = "UEFA Euro 2024"
