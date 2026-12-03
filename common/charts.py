"""Plotly charts used in the app (interactive)."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

NAVY, RED, GREEN, GREY, GOLD = "#1E3A8A", "#DC2626", "#16A34A", "#94A3B8", "#F59E0B"
LAYOUT = dict(template="plotly_white", margin=dict(l=10, r=10, t=50, b=10),
              font=dict(family="sans-serif", size=12))


def xg_scatter(df: pd.DataFrame) -> go.Figure:
    d = df.assign(xGF_pm=df.xGF / df.MP, xGA_pm=df.xGA / df.MP)
    fig = px.scatter(d, x="xGF_pm", y="xGA_pm", text="Team", size="MP",
                     hover_data={"GF": True, "GA": True, "Furthest stage": True,
                                 "xGF_pm": ":.2f", "xGA_pm": ":.2f"},
                     labels={"xGF_pm": "xG for per match", "xGA_pm": "xG against per match"},
                     color_discrete_sequence=[NAVY])
    fig.add_vline(x=d.xGF_pm.mean(), line_dash="dot", line_color=GREY)
    fig.add_hline(y=d.xGA_pm.mean(), line_dash="dot", line_color=GREY)
    fig.update_traces(textposition="top center", textfont_size=10, marker_opacity=0.75)
    fig.update_yaxes(autorange="reversed")  # better defences at the top
    fig.update_layout(title="Attack vs defence quality (xG per match) — top-right is best",
                      height=520, **LAYOUT)
    return fig


def goals_vs_xg(df: pd.DataFrame, top: int = 16) -> go.Figure:
    d = df.sort_values("GF", ascending=False).head(top)
    fig = go.Figure()
    fig.add_bar(x=d.Team, y=d.GF, name="Goals", marker_color=NAVY)
    fig.add_bar(x=d.Team, y=d.xGF, name="xG", marker_color=GOLD)
    fig.update_layout(barmode="group", title=f"Goals vs expected goals (top {top} attacks)",
                      height=420, legend=dict(orientation="h", y=1.1), **LAYOUT)
    return fig


def team_match_chart(d: pd.DataFrame, team: str) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=d.Match, y=d.xg_for, name=f"{team} xG", marker_color=NAVY)
    fig.add_bar(x=d.Match, y=d.xg_against, name="Opponent xG", marker_color=RED)
    fig.add_scatter(x=d.Match, y=d.goals_for, mode="markers", name=f"{team} goals",
                    marker=dict(symbol="diamond", size=12, color=GREEN,
                                line=dict(width=1, color="white")))
    fig.add_scatter(x=d.Match, y=d.goals_against, mode="markers", name="Goals conceded",
                    marker=dict(symbol="x", size=11, color="black"))
    fig.update_layout(barmode="group", title=f"{team}: match-by-match xG and goals",
                      height=420, legend=dict(orientation="h", y=1.12), **LAYOUT)
    return fig


def top_bar(df: pd.DataFrame, metric: str, n: int = 15) -> go.Figure:
    d = df.nlargest(n, metric).iloc[::-1]
    fig = px.bar(d, x=metric, y="Player", orientation="h", text=metric,
                 hover_data=["Team", "Minutes"], color_discrete_sequence=[NAVY])
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(title=f"Top {n} — {metric}", height=max(380, 26 * n), **LAYOUT)
    return fig


def player_scatter(df: pd.DataFrame, x: str, y: str, highlight: str | None) -> go.Figure:
    d = df.assign(Highlight=df.Player.eq(highlight).map({True: highlight, False: "Others"}))
    fig = px.scatter(d, x=x, y=y, color="Highlight", hover_name="Player",
                     hover_data=["Team", "Position", "Minutes"],
                     color_discrete_map={"Others": GREY, highlight: RED})
    fig.update_traces(marker=dict(size=9, opacity=0.8))
    for _, r in d.nlargest(6, y).iterrows():
        fig.add_annotation(x=r[x], y=r[y], text=r.Player, showarrow=False,
                           yshift=10, font=dict(size=10))
    fig.update_layout(title=f"{y} vs {x}", height=480, showlegend=False, **LAYOUT)
    return fig


def radar(pct: pd.DataFrame, name: str, group_label: str) -> go.Figure:
    r = pct.Percentile.tolist() + [pct.Percentile.iloc[0]]
    theta = pct.Metric.tolist() + [pct.Metric.iloc[0]]
    fig = go.Figure(go.Scatterpolar(r=r, theta=theta, fill="toself", name=name,
                                    line_color=NAVY, fillcolor="rgba(30,58,138,0.25)",
                                    hovertemplate="%{theta}: %{r}th pct<extra></extra>"))
    fig.update_layout(polar=dict(radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75])),
                      title=f"{name} — percentile vs {group_label}", height=440,
                      showlegend=False, **{**LAYOUT, "margin": dict(l=70, r=70, t=60, b=30)})
    return fig


def _half_pitch_shapes():
    line = dict(color="#334155", width=1.5)
    return [
        dict(type="rect", x0=60, y0=0, x1=120, y1=80, line=line),
        dict(type="rect", x0=102, y0=18, x1=120, y1=62, line=line),   # box
        dict(type="rect", x0=114, y0=30, x1=120, y1=50, line=line),   # 6-yard
        dict(type="rect", x0=120, y0=36, x1=122, y1=44, line=line),   # goal
        dict(type="path", path="M 102,32.7 Q 96,40 102,47.3", line=line),  # D (approx)
        dict(type="circle", x0=50, y0=30, x1=70, y1=50, line=line),   # centre circle
    ]


def shot_map(shots: pd.DataFrame, name: str) -> go.Figure:
    fig = go.Figure()
    if not shots.empty:
        shots = shots.assign(Result=shots.outcome.where(shots.outcome == "Goal", "No goal"))
        for res, colour in [("No goal", GREY), ("Goal", GREEN)]:
            s = shots[shots.Result == res]
            fig.add_scatter(
                x=s.x, y=s.y, mode="markers", name=res,
                marker=dict(size=8 + 40 * s.xg, color=colour, opacity=0.8,
                            line=dict(width=1, color="black")),
                customdata=s[["minute", "xg", "outcome", "body_part", "type"]],
                hovertemplate="min %{customdata[0]}<br>xG %{customdata[1]:.2f}<br>"
                              "%{customdata[2]} · %{customdata[3]} · %{customdata[4]}"
                              "<extra></extra>")
    fig.update_layout(shapes=_half_pitch_shapes(), height=430,
                      title=f"{name} — shot map (size = xG)",
                      xaxis=dict(range=[58, 123], visible=False),
                      yaxis=dict(range=[82, -2], visible=False, scaleanchor="x"),
                      plot_bgcolor="#ECFDF5", legend=dict(orientation="h", y=1.08), **LAYOUT)
    return fig
