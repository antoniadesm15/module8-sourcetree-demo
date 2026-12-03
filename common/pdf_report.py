"""PDF export (fpdf2 + matplotlib).

Plotly figures need an external browser engine (kaleido/Chrome) to be turned
into images, which is fragile on Streamlit Cloud. The PDF therefore redraws the
charts with matplotlib, which is a pure-Python dependency.
"""
import io
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from fpdf import FPDF  # noqa: E402

from common.config import APP_TITLE  # noqa: E402

FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"  # DejaVu ships with matplotlib
NAVY, RED, GREEN, GREY, GOLD = "#1E3A8A", "#DC2626", "#16A34A", "#94A3B8", "#F59E0B"


class Report(FPDF):
    def __init__(self, title: str, subtitle: str, user: str):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.title_txt, self.subtitle, self.user = title, subtitle, user
        self.add_font("DejaVu", "", str(FONT_DIR / "DejaVuSans.ttf"))
        self.add_font("DejaVu", "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
        self.set_auto_page_break(True, margin=18)
        self.set_margins(15, 15, 15)
        self.add_page()
        self._cover()

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("DejaVu", "", 8)
        self.set_text_color(100)
        self.cell(0, 6, f"{APP_TITLE} · {self.title_txt}", align="L")
        self.ln(8)

    def footer(self):
        self.set_y(-12)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(120)
        self.cell(0, 6, f"Data: StatsBomb Open Data · Generated "
                        f"{datetime.now():%d/%m/%Y %H:%M} by {self.user}", align="L")
        self.cell(0, 6, f"Page {self.page_no()}", align="R")

    def _cover(self):
        self.set_fill_color(30, 58, 138)
        self.rect(0, 0, 210, 32, "F")
        self.set_xy(15, 9)
        self.set_text_color(255)
        self.set_font("DejaVu", "B", 18)
        self.cell(0, 9, self.title_txt)
        self.set_xy(15, 19)
        self.set_font("DejaVu", "", 10)
        self.cell(0, 6, self.subtitle)
        self.set_text_color(0)
        self.set_y(40)

    def h2(self, text):
        self.ln(2)
        self.set_font("DejaVu", "B", 12)
        self.set_text_color(30, 58, 138)
        self.cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(0)

    def para(self, text, size=9):
        self.set_font("DejaVu", "", size)
        self.multi_cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(1)

    def kpis(self, items: dict):
        w = (self.w - 30) / len(items)
        self.set_fill_color(241, 245, 249)
        y = self.get_y()
        for i, (k, v) in enumerate(items.items()):
            self.set_xy(15 + i * w, y)
            self.set_font("DejaVu", "", 8)
            self.cell(w - 2, 5, k, fill=True)
            self.set_xy(15 + i * w, y + 5)
            self.set_font("DejaVu", "B", 13)
            self.cell(w - 2, 8, str(v), fill=True)
        self.set_y(y + 16)

    def table(self, df: pd.DataFrame, max_rows: int = 40, font_size: float = 7):
        df = df.head(max_rows).copy()
        self.set_font("DejaVu", "", font_size)
        avail = self.w - 30
        # width proportional to content length
        lens = [max(len(str(c)), df[c].astype(str).str.len().max() if len(df) else 0)
                for c in df.columns]
        lens = [min(max(l, 4), 26) for l in lens]
        widths = [max(avail * l / sum(lens), 9) for l in lens]
        widths = [w * avail / sum(widths) for w in widths]
        with self.table_ctx(widths, font_size) as t:
            row = t.row()
            for c in df.columns:
                row.cell(str(c))
            for _, r in df.iterrows():
                row = t.row()
                for v in r:
                    row.cell("" if pd.isna(v) else (f"{v:.2f}" if isinstance(v, float) else str(v)))
        self.ln(3)

    def table_ctx(self, widths, font_size):
        self.set_font("DejaVu", "", font_size)
        self.set_fill_color(255, 255, 255)
        self.set_text_color(0)
        return super().table(col_widths=widths, line_height=4.2,
                             cell_fill_color=(241, 245, 249), cell_fill_mode="ROWS",
                             headings_style=_heading_style(), text_align="LEFT",
                             first_row_as_headings=True, borders_layout="HORIZONTAL_LINES")

    def figure(self, fig, width=180, x=None, y=None):
        """Insert a matplotlib figure. Returns the bottom y of the image."""
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=170, bbox_inches="tight")
        plt.close(fig)
        buf.seek(0)
        info = self.image(buf, w=width, x=(self.w - width) / 2 if x is None else x, y=y)
        bottom = info.rendered_height + (y if y is not None else self.get_y() - info.rendered_height)
        self.ln(3)
        return bottom

    def output_bytes(self) -> bytes:
        return bytes(self.output())


def _heading_style():
    from fpdf.fonts import FontFace
    return FontFace(emphasis="BOLD", color=255, fill_color=(30, 58, 138))


# ---------- matplotlib versions of the app charts ----------
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})


def mpl_goals_vs_xg(df, top=16):
    d = df.sort_values("GF", ascending=False).head(top)
    fig, ax = plt.subplots(figsize=(9, 3.3))
    x = np.arange(len(d))
    ax.bar(x - 0.2, d.GF, 0.4, label="Goals", color=NAVY)
    ax.bar(x + 0.2, d.xGF, 0.4, label="xG", color=GOLD)
    ax.set_xticks(x, d.Team, rotation=45, ha="right")
    ax.legend(frameon=False)
    ax.set_title(f"Goals vs expected goals (top {top} attacks)", loc="left", fontweight="bold")
    return fig


def mpl_xg_scatter(df):
    d = df.assign(f=df.xGF / df.MP, a=df.xGA / df.MP)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.scatter(d.f, d.a, s=d.MP * 20, color=NAVY, alpha=0.7)
    for _, r in d.iterrows():
        ax.annotate(r.Team, (r.f, r.a), fontsize=6.5, xytext=(3, 3), textcoords="offset points")
    ax.axvline(d.f.mean(), ls=":", c=GREY)
    ax.axhline(d.a.mean(), ls=":", c=GREY)
    ax.invert_yaxis()
    ax.set_xlabel("xG for per match")
    ax.set_ylabel("xG against per match")
    ax.set_title("Attack vs defence quality — top-right is best", loc="left", fontweight="bold")
    return fig


def mpl_team_matches(d, team):
    fig, ax = plt.subplots(figsize=(9, 3.3))
    x = np.arange(len(d))
    ax.bar(x - 0.2, d.xg_for, 0.4, color=NAVY, label=f"{team} xG")
    ax.bar(x + 0.2, d.xg_against, 0.4, color=RED, label="Opponent xG")
    ax.scatter(x - 0.2, d.goals_for, marker="D", color=GREEN, zorder=3, label="Goals")
    ax.scatter(x + 0.2, d.goals_against, marker="x", color="black", zorder=3, label="Conceded")
    ax.set_xticks(x, d.Match, rotation=30, ha="right")
    ax.legend(frameon=False, ncol=4, fontsize=7)
    ax.set_title(f"{team}: match-by-match xG and goals", loc="left", fontweight="bold")
    return fig


def mpl_top_bar(df, metric, n=15):
    d = df.nlargest(n, metric).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.28 * n + 0.8))
    ax.barh(d.Player + " (" + d.Team + ")", d[metric], color=NAVY)
    for i, v in enumerate(d[metric]):
        ax.text(v, i, f" {v:g}", va="center", fontsize=7)
    ax.set_title(f"Top {n} — {metric}", loc="left", fontweight="bold")
    return fig


def mpl_radar(pct, name):
    labels = pct.Metric.tolist()
    vals = pct.Percentile.tolist()
    ang = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    vals, ang = vals + vals[:1], ang + ang[:1]
    fig, ax = plt.subplots(figsize=(4.2, 4.2), subplot_kw={"polar": True})
    ax.plot(ang, vals, color=NAVY)
    ax.fill(ang, vals, color=NAVY, alpha=0.25)
    ax.set_xticks(ang[:-1], labels, fontsize=7)
    ax.set_ylim(0, 100)
    ax.set_yticks([25, 50, 75], ["25", "50", "75"], fontsize=6)
    ax.set_title(f"{name} — percentiles", fontweight="bold", pad=16)
    return fig


def mpl_shot_map(shots, name):
    fig, ax = plt.subplots(figsize=(5, 4.4))
    ax.set_facecolor("#ECFDF5")
    for (x0, y0, w, h) in [(60, 0, 60, 80), (102, 18, 18, 44), (114, 30, 6, 20), (120, 36, 2, 8)]:
        ax.add_patch(plt.Rectangle((x0, y0), w, h, fill=False, ec="#334155", lw=1))
    if not shots.empty:
        goal = shots.outcome == "Goal"
        ax.scatter(shots[~goal].x, shots[~goal].y, s=30 + 600 * shots[~goal].xg,
                   c=GREY, ec="black", alpha=0.8, label="No goal")
        ax.scatter(shots[goal].x, shots[goal].y, s=30 + 600 * shots[goal].xg,
                   c=GREEN, ec="black", alpha=0.9, label="Goal")
        ax.legend(frameon=False, loc="lower left", fontsize=7)
    ax.set_xlim(58, 123)
    ax.set_ylim(82, -2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(f"{name} — shot map (size = xG)", loc="left", fontweight="bold")
    return fig
