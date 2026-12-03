"""Team logic: combines the SQLite aggregates with live match data from the API."""
import pandas as pd

from common.config import TOURNAMENTS
from models import api_model, db_model

STAGE_ORDER = {"Group Stage": 1, "Round of 16": 2, "Quarter-finals": 3,
               "Semi-finals": 4, "3rd Place Final": 4.5, "Final": 5}


def results(tournament: str) -> pd.DataFrame:
    """Full fixture list with scores, stadium and referee (API)."""
    comp, season = TOURNAMENTS[tournament]
    return api_model.get_matches(comp, season)


def standings(tournament: str) -> pd.DataFrame:
    """Team table from SQLite, enriched with the furthest stage + manager from the API."""
    table = db_model.team_summary(tournament)
    matches = results(tournament)
    long = pd.concat([
        matches[["Home", "Stage", "Home manager"]].set_axis(["Team", "Stage", "Manager"], axis=1),
        matches[["Away", "Stage", "Away manager"]].set_axis(["Team", "Stage", "Manager"], axis=1),
    ])
    long["order"] = long["Stage"].map(STAGE_ORDER)
    furthest = (long.sort_values("order").groupby("Team")
                .agg(**{"Furthest stage": ("Stage", "last"), "Manager": ("Manager", "last"),
                        "order": ("order", "max")}))
    out = table.merge(furthest, on="Team", how="left")
    out = out.sort_values(["order", "xGD"], ascending=False).drop(columns="order")
    return out.reset_index(drop=True)


def team_matches(tournament: str, team: str) -> pd.DataFrame:
    """Match-by-match stats for one team (SQLite) joined to match context (API)."""
    stats = db_model.team_match_stats(tournament)
    stats = stats[stats.team == team]
    ctx = results(tournament)[["match_id", "Stadium", "Referee", "Kick-off"]]
    df = stats.merge(ctx, on="match_id", how="left")
    df["Result"] = df.apply(lambda r: "W" if r.goals_for > r.goals_against
                            else ("D" if r.goals_for == r.goals_against else "L"), axis=1)
    df["Match"] = df["stage"].str.replace("Group Stage", "GS") + " vs " + df["opponent"]
    return df


def kpis(tournament: str) -> dict:
    df = db_model.team_match_stats(tournament)
    n = df.match_id.nunique()
    return {"matches": n, "teams": df.team.nunique(),
            "goals": int(df.goals_for.sum()),
            "goals_pm": df.goals_for.sum() / n if n else 0,
            "xg_pm": df.xg_for.sum() / n if n else 0}
