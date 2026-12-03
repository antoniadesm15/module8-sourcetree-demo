"""Player logic: per-90 metrics and percentiles (SQLite) + shots and lineups (API)."""
import pandas as pd

from models import api_model, db_model

PER90 = {
    "Goals/90": "Goals", "xG/90": "xG", "npxG/90": "npxG", "Shots/90": "Shots",
    "Assists/90": "Assists", "Key passes/90": "Key passes",
    "Prog passes/90": "Prog passes", "Dribbles/90": "Dribbles",
    "Tackles/90": "Tackles", "Interceptions/90": "Interceptions",
    "Pressures/90": "Pressures", "Recoveries/90": "Recoveries",
}

# Radar profile per position group
PROFILE = {
    "FWD": ["Goals/90", "npxG/90", "Shots/90", "Key passes/90", "Dribbles/90",
            "Pressures/90", "Pass %"],
    "MID": ["Key passes/90", "Prog passes/90", "Pass %", "Dribbles/90",
            "Tackles/90", "Interceptions/90", "Recoveries/90", "npxG/90"],
    "DEF": ["Tackles/90", "Interceptions/90", "Recoveries/90", "Pressures/90",
            "Prog passes/90", "Pass %", "Key passes/90"],
    "GK": ["Pass %", "Prog passes/90", "Recoveries/90"],
}
GROUP_LABEL = {"GK": "Goalkeepers", "DEF": "Defenders", "MID": "Midfielders",
               "FWD": "Forwards"}


def players(tournament: str) -> pd.DataFrame:
    df = db_model.player_totals(tournament)
    df["Group"] = df["Position"].map(db_model.position_groups()).fillna("MID")
    mins = df["Minutes"].where(df["Minutes"] > 0)
    for new, col in PER90.items():
        df[new] = (df[col] / mins * 90).round(2)
    df["Pass %"] = (100 * df["Passes cmp"] / df["Passes"].where(df["Passes"] > 0)).round(1)
    return df


def filter_players(df, teams, groups, min_minutes):
    out = df[df["Minutes"] >= min_minutes]
    if teams:
        out = out[out["Team"].isin(teams)]
    if groups:
        out = out[out["Group"].isin(groups)]
    return out


def percentiles(df: pd.DataFrame, player_id: int, min_minutes: int) -> pd.DataFrame:
    """Percentile of the player against his position group (same minutes threshold)."""
    player = df[df.player_id == player_id].iloc[0]
    pool = df[(df.Group == player.Group) & (df.Minutes >= min_minutes)]
    metrics = PROFILE[player.Group]
    rows = []
    for m in metrics:
        pct = (pool[m] < player[m]).mean() * 100 + (pool[m] == player[m]).mean() * 50
        rows.append({"Metric": m, "Value": player[m], "Percentile": round(pct)})
    return pd.DataFrame(rows), len(pool)


def match_log(tournament: str, player_id: int) -> pd.DataFrame:
    """Per-match stats (SQLite) + jersey / start / cards (API lineups)."""
    log = db_model.player_match_log(tournament, player_id)
    info = api_model.get_player_lineup_info(log.match_id.tolist(), int(player_id))
    if not info.empty:
        log = log.merge(info, on="match_id", how="left")
    return log


def shots(match_ids, player_id: int) -> pd.DataFrame:
    return api_model.get_player_shots([int(m) for m in match_ids], int(player_id))
