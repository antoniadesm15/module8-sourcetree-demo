# ⚽ Tournament Scouting Hub — Module 8 Task

Interactive Streamlit application for tournament scouting (UEFA Euro 2024 and
FIFA World Cup 2022). It combines two independent data sources on every page:

| Source | Type | What it provides |
|---|---|---|
| `data/football.db` | **SQLite** (local SQL database) | Player-match and team-match aggregates: minutes, goals, xG, shots, passes, progressive passes, dribbles, tackles, interceptions, pressures… |
| StatsBomb Open Data | **External HTTP API** (JSON over HTTPS) | Competitions, fixtures, scores, stadiums, referees, managers, line-ups and raw event data (shot maps) |

**Login:** `admin` / `admin`

**Public link:** https://marios-m8-scouting.streamlit.app/

## Features (mapped to the task rubric)

| Rubric item | Implementation |
|---|---|
| a) Login & session control | `common/login.py` – form, constant-time credential check against `.env`/`st.secrets`, state kept in `st.session_state` (user, login time), lockout after 5 failed attempts, logout clears the session. Every page calls `require_login()`. |
| b) Menu & navigation | `common/menu.py` – custom sidebar menu (`generarMenu`, Module 8 §6.4) with active-page highlight, global tournament filter shared by all pages, refresh-cache and logout buttons. Default page list hidden in `.streamlit/config.toml`. |
| c) Two data sources per page, shown as tables | Home: DB summary (SQLite) + competitions list and knockout results (API). Team Analysis: team table and match logs (SQLite) + fixtures/stadium/referee/manager (API). Player Analysis: per-90 table, percentiles, match log (SQLite) + line-ups and shot events (API). Each block shows a coloured badge with its source. |
| d) Charts, print, PDF | Plotly: goals vs xG, attack/defence xG scatter, match-by-match xG, top-15 ranking, metric scatter, percentile radar, shot map. 🖨️ *Print page* (browser print with print-specific CSS) and 📄 *Generate PDF* → ⬇️ *Download PDF* (fpdf2 + matplotlib) on every page. |
| e) Cache & publication | `@st.cache_resource` for the DB connection, `@st.cache_data(ttl=…)` for every SQL query and API call (TTL from `.env`), *Refresh data* button clears it. Deployable to Streamlit Community Cloud (steps below). |

## Project structure

```
├── .streamlit/
│   ├── config.toml            # theme + hide default page navigation
│   └── secrets.toml.example   # values to paste into Cloud "Secrets"
├── common/                    # shared utilities (MVC "view helpers")
│   ├── config.py              # settings from .env / st.secrets
│   ├── login.py               # authentication + session control
│   ├── menu.py                # custom sidebar menu (generarMenu)
│   ├── ui.py                  # page setup, CSS, print & PDF buttons
│   ├── charts.py              # Plotly charts
│   └── pdf_report.py          # PDF builder (fpdf2 + matplotlib)
├── controllers/               # business logic: combines both sources
│   ├── team_controller.py
│   └── player_controller.py
├── models/                    # data access layer
│   ├── db_model.py            # SQLite (source 1)
│   └── api_model.py           # StatsBomb HTTP API (source 2)
├── data/
│   ├── build_db.py            # ETL that builds football.db
│   └── football.db
├── pages/
│   ├── 1_team_analysis.py
│   └── 2_player_analysis.py
├── home.py                    # entry point (login + overview)
├── .env / .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python data/build_db.py        # optional: database is already included
streamlit run home.py
```

## Deploy to Streamlit Community Cloud

1. Push the folder to a **public GitHub repository** (`.env` is git-ignored — this is intended).
2. Go to <https://share.streamlit.io> → **Create app** → choose the repo, branch `main`, main file `home.py`.
3. In **Advanced settings → Secrets**, paste the content of `.streamlit/secrets.toml.example`.
4. Deploy and copy the public URL into this README and the report.

## Notes on the data

- Minutes are computed from the event stream (starting XI, substitutions, red cards), because the line-up clock in the open data is inconsistent in extra-time matches.
- Scores exclude penalty shoot-outs; shoot-out kicks are excluded from xG and shots.
- Possession % is estimated as each team's share of passes.
- Data © StatsBomb Open Data, used under its public licence.
