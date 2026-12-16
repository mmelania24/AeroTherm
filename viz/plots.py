"""Plotly engineering-plot theme and helpers.  Every plot uses calculated simulation data."""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

PALETTE = ["#38c6f4", "#ffb020", "#5dff9b", "#ff6a4a", "#c9a0ff", "#f2f2f2", "#ff4dc4", "#8fd3ff"]

pio.templates["aerotherm"] = go.layout.Template(
    layout=dict(
        paper_bgcolor="rgba(10,18,32,0.0)", plot_bgcolor="rgba(10,18,32,0.65)",
        font=dict(family="Inter, Segoe UI, sans-serif", color="#dfe9f3", size=12),
        colorway=PALETTE,
        xaxis=dict(gridcolor="rgba(120,160,200,0.15)", zerolinecolor="rgba(120,160,200,0.3)", linecolor="#2a4560", ticks="outside", showline=True),
        yaxis=dict(gridcolor="rgba(120,160,200,0.15)", zerolinecolor="rgba(120,160,200,0.3)", linecolor="#2a4560", ticks="outside", showline=True),
        legend=dict(bgcolor="rgba(10,18,32,0.6)", bordercolor="#2a4560", borderwidth=1),
        margin=dict(l=60, r=20, t=50, b=50),
        hoverlabel=dict(bgcolor="#0c1626"),
    ))
pio.templates.default = "aerotherm"


def line(x, ys: dict, title, xlabel, ylabel, height=330, dash=None, secondary=None, hlines=None, vlines=None):
    """ys: {label: array}.  hlines: [(y, label, color)], vlines: [(x, label, color)]."""
    fig = go.Figure()
    for i, (lab, y) in enumerate(ys.items()):
        fig.add_trace(go.Scatter(x=x, y=y, name=lab, mode="lines",
                                 line=dict(width=2.2, dash=(dash or {}).get(lab))))
    for (yv, lab, col) in (hlines or []):
        fig.add_hline(y=yv, line=dict(color=col, dash="dash", width=1.4), annotation_text=lab, annotation_position="top left")
    for (xv, lab, col) in (vlines or []):
        fig.add_vline(x=xv, line=dict(color=col, dash="dot", width=1.4), annotation_text=lab, annotation_position="top right")
    multi = len(ys) > 1
    # A horizontal legend goes below the x-axis title.  Legend y is a fraction of the plot-area height, so the offset
    # is computed from pixels (tick labels + axis title ≈ 58 px) to stay clear of the title at any chart height.
    H, t_m, b_m = height + (40 if multi else 0), 50, (50 + 70 if multi else 50)
    fig.update_layout(title=dict(text=title, x=0.01, font=dict(size=14)), xaxis_title=xlabel, yaxis_title=ylabel,
                      height=H,
                      legend=dict(orientation="h", x=0, y=-58 / max(H - t_m - b_m, 60), yanchor="top") if multi else dict(),
                      margin=dict(l=60, r=20, t=t_m, b=b_m))
    return fig


def config():
    return {"displaylogo": False, "toImageButtonOptions": {"format": "png", "scale": 3, "filename": "aerotherm_plot"}}
