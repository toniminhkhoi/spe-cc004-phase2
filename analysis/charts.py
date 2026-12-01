"""Publication-ready charts for Part 7 validation and 3-mechanism comparison.

Dual backend:
  - Native pure-Python SVG renderer (always available, zero dependencies)
  - Matplotlib renderer for PNG and PDF (automatically used when matplotlib is installed)

All synthetic demo charts carry a prominent banner watermark so demo figures
can never be mistaken for final shared-machine benchmark results.
"""

from __future__ import annotations

import html
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from .ingest import _to_float
except ImportError:
    from ingest import _to_float


DEFAULT_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"]
DEFAULT_MARKERS = ["o", "s", "^", "D", "v"]


def _has_matplotlib() -> bool:
    try:
        import matplotlib  # noqa: F401
        return True
    except ImportError:
        return False


def _nice_ticks(vmin: float, vmax: float, target: int = 5, log_scale: bool = False) -> List[float]:
    if not (math.isfinite(vmin) and math.isfinite(vmax)):
        return [0.0, 1.0]
    if log_scale:
        lo = max(vmin, 1e-6)
        hi = max(vmax, lo * 1.5)
        e_lo = math.floor(math.log10(lo))
        e_hi = math.ceil(math.log10(hi))
        ticks = [10.0 ** e for e in range(e_lo, e_hi + 1)]
        if len(ticks) <= 3:
            extra = []
            for e in range(e_lo, e_hi + 1):
                for mult in (1.0, 2.0, 5.0):
                    v = mult * (10.0 ** e)
                    if lo * 0.8 <= v <= hi * 1.25:
                        extra.append(v)
            if len(extra) >= 3:
                return sorted(set(extra))
        return ticks

    if vmax <= vmin:
        vmax = vmin + 1.0
    span = vmax - vmin
    raw_step = span / max(1, target)
    mag = 10.0 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    if norm <= 1.5:
        step = 1.0 * mag
    elif norm <= 3.0:
        step = 2.0 * mag
    elif norm <= 7.0:
        step = 5.0 * mag
    else:
        step = 10.0 * mag
    start = math.floor(vmin / step) * step
    end = math.ceil(vmax / step) * step
    ticks = []
    val = start
    while val <= end + 1e-9 * step and len(ticks) < 30:
        ticks.append(0.0 if abs(val) < 1e-12 else val)
        val += step
    return ticks


def _fmt_tick(v: float) -> str:
    if abs(v) >= 1000:
        return f"{v:,.0f}"
    if abs(v) >= 10 or v == 0:
        return f"{v:g}"
    return f"{v:.2g}"


# ---------------------------------------------------------------------------
# Pure-stdlib SVG Multi-Panel Canvas
# ---------------------------------------------------------------------------
class _SvgPanel:
    def __init__(
        self,
        x0: float,
        y0: float,
        w: float,
        h: float,
        title: str,
        xlabel: str,
        ylabel: str,
        log_y: bool = False,
    ) -> None:
        self.x0 = x0
        self.y0 = y0
        self.w = w
        self.h = h
        self.title = title
        self.xlabel = xlabel
        self.ylabel = ylabel
        self.log_y = log_y
        self.y_min_bound: Optional[float] = None
        self.y_max_bound: Optional[float] = None
        self.series: List[Dict[str, Any]] = []
        self.vlines: List[Tuple[float, str, str]] = []
        self.hlines: List[Tuple[float, str, str]] = []
        self.hbands: List[Tuple[float, float, str]] = []
        self.diag_line: Optional[Tuple[str, str]] = None
        self.bars: List[Dict[str, Any]] = []
        self.x_categories: Optional[List[str]] = None

    def add_line(
        self,
        xs: Sequence[float],
        ys: Sequence[float],
        yerr: Optional[Sequence[Optional[float]]],
        label: str,
        color: str,
        marker: str = "o",
        dashed: bool = False,
        hollow: bool = False,
    ) -> None:
        pts = []
        for i, (x, y) in enumerate(zip(xs, ys)):
            if not (math.isfinite(x) and math.isfinite(y)):
                continue
            if self.log_y and y <= 0:
                continue
            e = yerr[i] if (yerr is not None and i < len(yerr)) else None
            if e is not None and not math.isfinite(e):
                e = None
            pts.append((float(x), float(y), e))
        if pts:
            self.series.append({
                "pts": pts,
                "label": label,
                "color": color,
                "marker": marker,
                "dashed": dashed,
                "hollow": hollow,
            })

    def add_bar_group(
        self,
        categories: Sequence[str],
        values: Sequence[float],
        label: str,
        color: str,
    ) -> None:
        self.x_categories = list(categories)
        self.bars.append({"values": list(values), "label": label, "color": color})

    def add_vline(self, x: float, label: str = "", color: str = "#777777") -> None:
        if math.isfinite(x):
            self.vlines.append((float(x), label, color))

    def add_hline(self, y: float, label: str = "", color: str = "#777777") -> None:
        if math.isfinite(y):
            self.hlines.append((float(y), label, color))

    def add_hband(self, y0: float, y1: float, color: str = "#2ca02c") -> None:
        self.hbands.append((float(y0), float(y1), color))

    def add_identity_line(self, label: str = "Ideal X = lambda", color: str = "#888888") -> None:
        self.diag_line = (label, color)

    def _marker_svg(self, cx: float, cy: float, marker: str, color: str, hollow: bool) -> str:
        fill = "#ffffff" if hollow else color
        sw = 1.8 if hollow else 1.0
        r = 4.2
        if marker == "s":
            return (
                f'<rect x="{cx - r:.2f}" y="{cy - r:.2f}" width="{2*r:.2f}" height="{2*r:.2f}" '
                f'fill="{fill}" stroke="{color}" stroke-width="{sw}"/>'
            )
        if marker == "^":
            pts = f"{cx:.2f},{cy - r*1.2:.2f} {cx - r*1.1:.2f},{cy + r:.2f} {cx + r*1.1:.2f},{cy + r:.2f}"
            return f'<polygon points="{pts}" fill="{fill}" stroke="{color}" stroke-width="{sw}"/>'
        if marker == "D":
            pts = f"{cx:.2f},{cy - r*1.15:.2f} {cx + r*1.15:.2f},{cy:.2f} {cx:.2f},{cy + r*1.15:.2f} {cx - r*1.15:.2f},{cy:.2f}"
            return f'<polygon points="{pts}" fill="{fill}" stroke="{color}" stroke-width="{sw}"/>'
        return f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}" stroke="{color}" stroke-width="{sw}"/>'

    def render(self) -> str:
        pl, pr, pt, pb = 68.0, 20.0, 34.0, 52.0
        px0 = self.x0 + pl
        py0 = self.y0 + pt
        pw = self.w - pl - pr
        ph = self.h - pt - pb

        parts: List[str] = []
        # Panel background and border
        parts.append(
            f'<rect x="{px0:.1f}" y="{py0:.1f}" width="{pw:.1f}" height="{ph:.1f}" '
            f'fill="#fcfcfd" stroke="#cccccc" stroke-width="1"/>'
        )
        # Title
        parts.append(
            f'<text x="{px0 + pw / 2:.1f}" y="{self.y0 + 20:.1f}" text-anchor="middle" '
            f'font-size="13" font-weight="600" fill="#1f2937">{html.escape(self.title)}</text>'
        )

        # Bar chart mode
        if self.bars and self.x_categories:
            all_y = [0.0]
            for b in self.bars:
                all_y.extend(v for v in b["values"] if math.isfinite(v))
            for y0b, y1b, _ in self.hbands:
                all_y.extend([y0b, y1b])
            ymin = min(all_y) * 1.15 if min(all_y) < 0 else 0.0
            ymax = max(all_y) * 1.18 if max(all_y) > 0 else 10.0
            if ymax <= ymin:
                ymax = ymin + 10.0
            yticks = _nice_ticks(ymin, ymax, target=5, log_scale=False)
            ymin, ymax = min(yticks[0], ymin), max(yticks[-1], ymax)

            def sy(v: float) -> float:
                return py0 + ph - ((v - ymin) / (ymax - ymin)) * ph

            # Horizontal bands
            for y0b, y1b, col in self.hbands:
                by_top = sy(max(y0b, y1b))
                by_bot = sy(min(y0b, y1b))
                parts.append(
                    f'<rect x="{px0:.1f}" y="{by_top:.1f}" width="{pw:.1f}" height="{max(1.0, by_bot - by_top):.1f}" '
                    f'fill="{col}" fill-opacity="0.10"/>'
                )

            # Grid & Y ticks
            for yt in yticks:
                gy = sy(yt)
                if py0 - 1 <= gy <= py0 + ph + 1:
                    parts.append(
                        f'<line x1="{px0:.1f}" y1="{gy:.1f}" x2="{px0 + pw:.1f}" y2="{gy:.1f}" '
                        f'stroke="#e5e7eb" stroke-width="1"/>'
                    )
                    parts.append(
                        f'<text x="{px0 - 8:.1f}" y="{gy + 4:.1f}" text-anchor="end" '
                        f'font-size="10.5" fill="#4b5563">{html.escape(_fmt_tick(yt))}</text>'
                    )

            # Zero line
            y_zero = sy(0.0)
            parts.append(
                f'<line x1="{px0:.1f}" y1="{y_zero:.1f}" x2="{px0 + pw:.1f}" y2="{y_zero:.1f}" '
                f'stroke="#6b7280" stroke-width="1.2"/>'
            )

            ncat = len(self.x_categories)
            ngrp = len(self.bars)
            cat_w = pw / max(1, ncat)
            bar_w = min(22.0, (cat_w * 0.72) / max(1, ngrp))

            for ci, cat in enumerate(self.x_categories):
                cx_center = px0 + (ci + 0.5) * cat_w
                group_w = bar_w * ngrp
                start_x = cx_center - 0.5 * group_w
                for bi, b in enumerate(self.bars):
                    val = b["values"][ci] if ci < len(b["values"]) else math.nan
                    if not math.isfinite(val):
                        continue
                    bx = start_x + bi * bar_w
                    by = sy(max(0.0, val))
                    bh = abs(sy(val) - y_zero)
                    parts.append(
                        f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w - 1.5:.1f}" height="{max(1.0, bh):.1f}" '
                        f'fill="{b["color"]}" fill-opacity="0.85"/>'
                    )
                parts.append(
                    f'<text x="{cx_center:.1f}" y="{py0 + ph + 16:.1f}" text-anchor="middle" '
                    f'font-size="9.5" fill="#374151">{html.escape(cat)}</text>'
                )

            # Legend top-right
            lx = px0 + 10
            ly = py0 + 12
            for b in self.bars:
                parts.append(f'<rect x="{lx:.1f}" y="{ly - 8:.1f}" width="10" height="10" fill="{b["color"]}"/>')
                parts.append(
                    f'<text x="{lx + 14:.1f}" y="{ly + 1:.1f}" font-size="10" fill="#1f2937">{html.escape(b["label"])}</text>'
                )
                ly += 15

            parts.append(
                f'<text x="{px0 + pw / 2:.1f}" y="{self.y0 + self.h - 10:.1f}" text-anchor="middle" '
                f'font-size="11" fill="#374151">{html.escape(self.xlabel)}</text>'
            )
            parts.append(
                f'<text x="{self.x0 + 16:.1f}" y="{py0 + ph / 2:.1f}" text-anchor="middle" '
                f'transform="rotate(-90 {self.x0 + 16:.1f} {py0 + ph / 2:.1f})" '
                f'font-size="11" fill="#374151">{html.escape(self.ylabel)}</text>'
            )
            return "\n".join(parts)

        # Line/scatter chart mode
        all_x = [p[0] for s in self.series for p in s["pts"]]
        all_y = []
        for s in self.series:
            for _, y, e in s["pts"]:
                all_y.append(y)
                if e is not None and math.isfinite(e):
                    all_y.append(y + e)
                    if not self.log_y or (y - e) > 0:
                        all_y.append(max(0.0, y - e) if not self.log_y else (y - e))
        for yv, _, _ in self.hlines:
            if not self.log_y or yv > 0:
                all_y.append(yv)

        if not all_x or not all_y:
            parts.append(
                f'<text x="{px0 + pw / 2:.1f}" y="{py0 + ph / 2:.1f}" text-anchor="middle" '
                f'font-size="12" fill="#6b7280">No data available</text>'
            )
            return "\n".join(parts)

        xmin = min(all_x)
        xmax = max(all_x)
        if xmax == xmin:
            xmin -= 10.0
            xmax += 10.0
        xpad = 0.05 * (xmax - xmin)
        xmin_p = max(0.0, xmin - xpad) if xmin >= 0 else xmin - xpad
        xmax_p = xmax + xpad

        if self.log_y:
            ymin = min(v for v in all_y if v > 0)
            ymax = max(v for v in all_y if v > 0)
            yticks = _nice_ticks(ymin, ymax, target=5, log_scale=True)
            ymin_p = min(yticks[0], ymin * 0.8)
            ymax_p = max(yticks[-1], ymax * 1.25)

            def sy(v: float) -> float:
                lv = math.log10(max(v, ymin_p * 0.5))
                return py0 + ph - ((lv - math.log10(ymin_p)) / (math.log10(ymax_p) - math.log10(ymin_p))) * ph
        else:
            ymin = min(0.0, min(all_y)) if min(all_y) >= 0 else min(all_y)
            ymax = max(all_y) * 1.12 if max(all_y) > 0 else 1.0
            yticks = _nice_ticks(ymin, ymax, target=5, log_scale=False)
            ymin_p = min(yticks[0], ymin)
            ymax_p = max(yticks[-1], ymax)

            def sy(v: float) -> float:
                return py0 + ph - ((v - ymin_p) / (ymax_p - ymin_p)) * ph

        xticks = _nice_ticks(xmin_p, xmax_p, target=6, log_scale=False)
        xmin_p = min(xmin_p, xticks[0])
        xmax_p = max(xmax_p, xticks[-1])

        def sx(v: float) -> float:
            return px0 + ((v - xmin_p) / (xmax_p - xmin_p)) * pw

        # Gridlines and ticks
        for xt in xticks:
            gx = sx(xt)
            if px0 - 1 <= gx <= px0 + pw + 1:
                parts.append(
                    f'<line x1="{gx:.1f}" y1="{py0:.1f}" x2="{gx:.1f}" y2="{py0 + ph:.1f}" '
                    f'stroke="#eceff3" stroke-width="1"/>'
                )
                parts.append(
                    f'<text x="{gx:.1f}" y="{py0 + ph + 16:.1f}" text-anchor="middle" '
                    f'font-size="10.5" fill="#4b5563">{html.escape(_fmt_tick(xt))}</text>'
                )

        for yt in yticks:
            gy = sy(yt)
            if py0 - 1 <= gy <= py0 + ph + 1:
                parts.append(
                    f'<line x1="{px0:.1f}" y1="{gy:.1f}" x2="{px0 + pw:.1f}" y2="{gy:.1f}" '
                    f'stroke="#eceff3" stroke-width="1"/>'
                )
                parts.append(
                    f'<text x="{px0 - 8:.1f}" y="{gy + 4:.1f}" text-anchor="end" '
                    f'font-size="10.5" fill="#4b5563">{html.escape(_fmt_tick(yt))}</text>'
                )

        # Diagonal identity line (e.g. X = lambda)
        if self.diag_line is not None and not self.log_y:
            dlabel, dcol = self.diag_line
            v0 = max(xmin_p, ymin_p)
            v1 = min(xmax_p, ymax_p)
            if v1 > v0:
                parts.append(
                    f'<line x1="{sx(v0):.1f}" y1="{sy(v0):.1f}" x2="{sx(v1):.1f}" y2="{sy(v1):.1f}" '
                    f'stroke="{dcol}" stroke-width="1.2" stroke-dasharray="3,4"/>'
                )
                parts.append(
                    f'<text x="{sx(v1) - 4:.1f}" y="{sy(v1) + 12:.1f}" text-anchor="end" '
                    f'font-size="9.5" fill="{dcol}">{html.escape(dlabel)}</text>'
                )

        # Reference vertical lines
        for xv, vlabel, vcol in self.vlines:
            if xmin_p <= xv <= xmax_p:
                gx = sx(xv)
                parts.append(
                    f'<line x1="{gx:.1f}" y1="{py0:.1f}" x2="{gx:.1f}" y2="{py0 + ph:.1f}" '
                    f'stroke="{vcol}" stroke-width="1.2" stroke-dasharray="5,4"/>'
                )
                if vlabel:
                    parts.append(
                        f'<text x="{gx + 4:.1f}" y="{py0 + 13:.1f}" font-size="9.5" fill="{vcol}">'
                        f'{html.escape(vlabel)}</text>'
                    )

        # Reference horizontal lines
        for yv, hlabel, hcol in self.hlines:
            if ymin_p <= yv <= ymax_p:
                gy = sy(yv)
                parts.append(
                    f'<line x1="{px0:.1f}" y1="{gy:.1f}" x2="{px0 + pw:.1f}" y2="{gy:.1f}" '
                    f'stroke="{hcol}" stroke-width="1.2" stroke-dasharray="5,4"/>'
                )
                if hlabel:
                    parts.append(
                        f'<text x="{px0 + pw - 4:.1f}" y="{gy - 4:.1f}" text-anchor="end" '
                        f'font-size="9.5" fill="{hcol}">{html.escape(hlabel)}</text>'
                    )

        # Series curves, CI error bars, and markers
        for s in self.series:
            pts = sorted(s["pts"], key=lambda t: t[0])
            col = s["color"]
            dash = ' stroke-dasharray="6,4"' if s["dashed"] else ""
            poly = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y, _ in pts)
            parts.append(f'<polyline points="{poly}" fill="none" stroke="{col}" stroke-width="2.0"{dash}/>')

            for x, y, e in pts:
                cx = sx(x)
                cy = sy(y)
                if e is not None and e > 0:
                    y_hi = y + e
                    y_lo = max(ymin_p, y - e) if self.log_y else max(ymin_p, y - e)
                    ey1 = max(py0, min(py0 + ph, sy(y_hi)))
                    ey2 = max(py0, min(py0 + ph, sy(y_lo)))
                    parts.append(
                        f'<line x1="{cx:.2f}" y1="{ey1:.2f}" x2="{cx:.2f}" y2="{ey2:.2f}" '
                        f'stroke="{col}" stroke-width="1.3" stroke-opacity="0.85"/>'
                    )
                    parts.append(
                        f'<line x1="{cx - 3.5:.2f}" y1="{ey1:.2f}" x2="{cx + 3.5:.2f}" y2="{ey1:.2f}" '
                        f'stroke="{col}" stroke-width="1.3"/>'
                    )
                    parts.append(
                        f'<line x1="{cx - 3.5:.2f}" y1="{ey2:.2f}" x2="{cx + 3.5:.2f}" y2="{ey2:.2f}" '
                        f'stroke="{col}" stroke-width="1.3"/>'
                    )
                parts.append(self._marker_svg(cx, cy, s["marker"], col, s["hollow"]))

        # Legend box (top-left inside plot)
        if self.series:
            lw = min(pw - 16, max(120, max(len(s["label"]) for s in self.series) * 6.2 + 34))
            lh = len(self.series) * 16 + 10
            lx = px0 + 8
            ly = py0 + 8
            parts.append(
                f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{lw:.1f}" height="{lh:.1f}" rx="4" '
                f'fill="#ffffff" fill-opacity="0.90" stroke="#d1d5db" stroke-width="0.9"/>'
            )
            for idx, s in enumerate(self.series):
                cy = ly + 13 + idx * 16
                dash = ' stroke-dasharray="4,3"' if s["dashed"] else ""
                parts.append(
                    f'<line x1="{lx + 7:.1f}" y1="{cy:.1f}" x2="{lx + 24:.1f}" y2="{cy:.1f}" '
                    f'stroke="{s["color"]}" stroke-width="2"{dash}/>'
                )
                parts.append(self._marker_svg(lx + 15.5, cy, s["marker"], s["color"], s["hollow"]))
                parts.append(
                    f'<text x="{lx + 30:.1f}" y="{cy + 3.5:.1f}" font-size="10" fill="#1f2937">'
                    f'{html.escape(s["label"])}</text>'
                )

        # Axis titles
        parts.append(
            f'<text x="{px0 + pw / 2:.1f}" y="{self.y0 + self.h - 10:.1f}" text-anchor="middle" '
            f'font-size="11" fill="#374151">{html.escape(self.xlabel)}</text>'
        )
        parts.append(
            f'<text x="{self.x0 + 16:.1f}" y="{py0 + ph / 2:.1f}" text-anchor="middle" '
            f'transform="rotate(-90 {self.x0 + 16:.1f} {py0 + ph / 2:.1f})" '
            f'font-size="11" fill="#374151">{html.escape(self.ylabel)}</text>'
        )
        return "\n".join(parts)


def _write_svg_figure(
    path: Path,
    width: float,
    height: float,
    suptitle: str,
    subtitle: str,
    panels: Sequence[_SvgPanel],
    is_synthetic: bool = False,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    header_h = 56.0
    banner_h = 26.0 if is_synthetic else 0.0
    total_h = height + header_h + banner_h
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{total_h:.0f}" '
        f'viewBox="0 0 {width:.0f} {total_h:.0f}" font-family="Segoe UI, Arial, Helvetica, sans-serif">',
        f'<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    y_cursor = 0.0
    if is_synthetic:
        parts.append(
            f'<rect x="0" y="0" width="{width:.0f}" height="{banner_h:.0f}" fill="#fef2f2"/>'
            f'<text x="{width / 2:.1f}" y="17" text-anchor="middle" font-size="11.5" '
            f'font-weight="700" fill="#b91c1c">'
            f'SYNTHETIC DEMO DATA — PIPELINE VERIFICATION ONLY — DO NOT USE IN FINAL REPORT'
            f'</text>'
        )
        y_cursor += banner_h

    parts.append(
        f'<text x="{width / 2:.1f}" y="{y_cursor + 24:.1f}" text-anchor="middle" '
        f'font-size="15.5" font-weight="700" fill="#111827">{html.escape(suptitle)}</text>'
    )
    parts.append(
        f'<text x="{width / 2:.1f}" y="{y_cursor + 43:.1f}" text-anchor="middle" '
        f'font-size="11" fill="#4b5563">{html.escape(subtitle)}</text>'
    )

    # Shift panels vertically below header
    parts.append(f'<g transform="translate(0,{y_cursor + header_h:.1f})">')
    for p in panels:
        parts.append(p.render())
    parts.append("</g>")
    parts.append("</svg>\n")
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Matplotlib optional PNG/PDF mirror renderer
# ---------------------------------------------------------------------------
def _render_matplotlib_figure(
    out_stem: Path,
    formats: Sequence[str],
    ncols: int,
    nrows: int,
    suptitle: str,
    subtitle: str,
    panels: Sequence[_SvgPanel],
    is_synthetic: bool = False,
    share_y: bool = False,
    shared_legend_top: bool = False,
) -> List[Path]:
    mp_formats = [f for f in formats if f in ("png", "pdf")]
    if not mp_formats or not _has_matplotlib():
        return []

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(
        nrows,
        ncols,
        figsize=(6.2 * ncols, 4.4 * nrows),
        squeeze=False,
        sharey=share_y,
    )
    flat_axes = [ax for row in axes for ax in row]
    shared_handles: List[Any] = []
    shared_labels: List[str] = []

    for idx, panel in enumerate(panels):
        if idx >= len(flat_axes):
            break
        ax = flat_axes[idx]
        if panel.bars and panel.x_categories:
            ncat = len(panel.x_categories)
            ngrp = len(panel.bars)
            width = 0.72 / max(1, ngrp)
            for y0b, y1b, col in panel.hbands:
                ax.axhspan(y0b, y1b, color=col, alpha=0.10)
            for bi, b in enumerate(panel.bars):
                xs = [ci - 0.36 + (bi + 0.5) * width for ci in range(ncat)]
                vals = [v if math.isfinite(v) else 0.0 for v in b["values"]]
                ax.bar(xs, vals, width=width * 0.92, label=b["label"], color=b["color"], alpha=0.85)
            ax.axhline(0.0, color="#6b7280", linewidth=1.0)
            for yv, hlabel, hcol in panel.hlines:
                ax.axhline(yv, linestyle="--", color=hcol, linewidth=1.0, alpha=0.8)
                if hlabel and (not share_y or idx == len(panels) - 1):
                    ax.text(
                        0.985,
                        yv,
                        hlabel,
                        transform=ax.get_yaxis_transform(),
                        fontsize=7.2,
                        color=hcol,
                        va="bottom" if yv >= 0 else "top",
                        ha="right",
                        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.65, "pad": 0.4},
                    )
            ax.set_xticks(range(ncat))
            ax.set_xticklabels(panel.x_categories, fontsize=8, rotation=20, ha="right")
        else:
            all_ys: List[float] = []
            for s in panel.series:
                pts = sorted(s["pts"], key=lambda t: t[0])
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                all_ys.extend(ys)
                errs = [p[2] if p[2] is not None else 0.0 for p in pts]
                ls = "--" if s["dashed"] else "-"
                mfc = "white" if s["hollow"] else s["color"]
                yerr_arg: Any = None
                if any(e > 0 for e in errs):
                    if panel.y_min_bound is not None or panel.y_max_bound is not None or panel.log_y:
                        low_errs: List[float] = []
                        high_errs: List[float] = []
                        for y, e in zip(ys, errs):
                            if panel.y_min_bound is not None:
                                lo_e = min(e, max(0.0, y - panel.y_min_bound))
                            elif panel.log_y:
                                lo_e = min(e, max(0.0, y * 0.99))
                            else:
                                lo_e = e
                            if panel.y_max_bound is not None:
                                hi_e = min(e, max(0.0, panel.y_max_bound - y))
                            else:
                                hi_e = e
                            low_errs.append(lo_e)
                            high_errs.append(hi_e)
                        yerr_arg = [low_errs, high_errs]
                    else:
                        yerr_arg = errs
                ax.errorbar(
                    xs,
                    ys,
                    yerr=yerr_arg,
                    label=s["label"],
                    color=s["color"],
                    marker=s["marker"],
                    markerfacecolor=mfc,
                    linestyle=ls,
                    capsize=3.5,
                    linewidth=1.8,
                )
            if panel.diag_line is not None:
                dlabel, dcol = panel.diag_line
                xlim = ax.get_xlim()
                hi = min(xlim[1], ax.get_ylim()[1])
                ax.plot([0, hi], [0, hi], linestyle=":", color=dcol, label=dlabel)
            if panel.log_y:
                ax.set_yscale("log")
            elif panel.y_min_bound is not None and panel.y_max_bound is not None:
                pad = 0.04 * (panel.y_max_bound - panel.y_min_bound)
                ax.set_ylim(panel.y_min_bound - pad, panel.y_max_bound + pad)
            elif panel.y_min_bound is not None:
                cur_lo, cur_hi = ax.get_ylim()
                if all_ys and min(all_ys) <= panel.y_min_bound + 1e-9:
                    ax.set_ylim(bottom=panel.y_min_bound - 0.025 * max(1.0, cur_hi - panel.y_min_bound))
                else:
                    ax.set_ylim(bottom=panel.y_min_bound)

            xlim = ax.get_xlim()
            xspan = max(1e-9, xlim[1] - xlim[0])
            for xv, vlabel, vcol in panel.vlines:
                ax.axvline(xv, linestyle="--", color=vcol, linewidth=1.1, alpha=0.8)
                if vlabel:
                    near_right = (xv - xlim[0]) > 0.72 * xspan
                    ax.text(
                        xv,
                        0.97,
                        f"{vlabel} " if near_right else f" {vlabel}",
                        transform=ax.get_xaxis_transform(),
                        fontsize=7.5,
                        color=vcol,
                        va="top",
                        ha="right" if near_right else "left",
                        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.65, "pad": 0.6},
                    )
            for yv, hlabel, hcol in panel.hlines:
                ax.axhline(yv, linestyle="--", color=hcol, linewidth=1.1, alpha=0.8)
                if hlabel:
                    ax.text(
                        0.985,
                        yv,
                        hlabel,
                        transform=ax.get_yaxis_transform(),
                        fontsize=7.5,
                        color=hcol,
                        va="bottom" if yv >= 0 else "top",
                        ha="right",
                        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.65, "pad": 0.5},
                    )

        ax.set_title(panel.title, fontsize=11)
        ax.set_xlabel(panel.xlabel, fontsize=10)
        if not share_y or (idx % ncols == 0):
            ax.set_ylabel(panel.ylabel, fontsize=10)
        ax.grid(alpha=0.25)
        h, l = ax.get_legend_handles_labels()
        if l:
            if shared_legend_top:
                if not shared_labels:
                    shared_handles, shared_labels = h, l
            else:
                ax.legend(fontsize=8.5, loc="best")

    if share_y:
        # Ensure shared y-axis starts at y_min_bound (e.g. 0) when requested
        min_bounds = [p.y_min_bound for p in panels if p.y_min_bound is not None]
        if min_bounds and not any(p.log_y for p in panels):
            flat_axes[0].set_ylim(bottom=min(min_bounds))

    for j in range(len(panels), len(flat_axes)):
        flat_axes[j].axis("off")

    full_title = suptitle + "\n" + subtitle
    if is_synthetic:
        full_title = "[SYNTHETIC DEMO — DO NOT USE IN FINAL REPORT]\n" + full_title
    title_fs = 9.5 if ncols == 1 else 11.5
    fig.suptitle(full_title, fontsize=title_fs, fontweight="bold", y=0.985)
    if shared_legend_top and shared_labels:
        fig.legend(
            shared_handles,
            shared_labels,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.875),
            ncol=min(4, len(shared_labels)),
            fontsize=9.0,
            frameon=True,
        )
        fig.tight_layout(rect=[0, 0, 1, 0.81])
    else:
        fig.tight_layout(rect=[0, 0, 1, 0.90 if ncols == 1 else 0.92])

    saved: List[Path] = []
    for fmt in mp_formats:
        p = out_stem.with_suffix(f".{fmt}")
        fig.savefig(p, dpi=180)
        saved.append(p)
    plt.close(fig)
    return saved


# ---------------------------------------------------------------------------
# High-level chart generators for Part 7
# ---------------------------------------------------------------------------
def _mech_style(mech: str, idx: int, mechs_cfg: Dict[str, Dict[str, Any]]) -> Tuple[str, str, str]:
    info = mechs_cfg.get(mech, {})
    label = str(info.get("short_label") or info.get("label") or mech)
    color = str(info.get("color") or DEFAULT_COLORS[idx % len(DEFAULT_COLORS)])
    marker = str(info.get("marker") or DEFAULT_MARKERS[idx % len(DEFAULT_MARKERS)])
    return label, color, marker


def generate_all_charts(
    measured_agg: Sequence[Dict[str, Any]],
    comparison_rows: Sequence[Dict[str, Any]],
    verdicts: Dict[str, Dict[str, Any]],
    cfg: Dict[str, Any],
    charts_dir: Path,
    is_synthetic: bool = False,
) -> List[Path]:
    """Generate the complete Part 7 comparison and validation chart suite."""
    charts_dir.mkdir(parents=True, exist_ok=True)
    formats = list(cfg.get("outputs", {}).get("formats", ["svg", "png", "pdf"]))
    mechs_cfg = cfg.get("mechanisms", {})
    conf_pct = int(round(float(cfg.get("confidence", 0.95)) * 100))

    by_wl_meas: Dict[Tuple[float, float], List[Dict[str, Any]]] = defaultdict(list)
    for r in measured_agg:
        by_wl_meas[(float(r["cpu_ms"]), float(r["io_ms"]))].append(r)

    by_wl_cmp: Dict[Tuple[float, float], List[Dict[str, Any]]] = defaultdict(list)
    for r in comparison_rows:
        by_wl_cmp[(float(r["cpu_ms"]), float(r["io_ms"]))].append(r)

    mech_order = [
        m for m in mechs_cfg.keys() if any(r["mechanism"] == m for r in measured_agg)
    ] + sorted({r["mechanism"] for r in measured_agg if r["mechanism"] not in mechs_cfg})

    written: List[Path] = []

    for (cpu_ms, io_ms), rows in sorted(by_wl_meas.items()):
        wl_tag = f"cpu{cpu_ms:g}_io{io_ms:g}"
        cap1 = 1000.0 / cpu_ms if cpu_ms > 0 else math.nan
        max_c = max(int(r["servers_c"]) for r in rows)
        cap_c = max_c * 1000.0 / cpu_ms if cpu_ms > 0 else math.nan

        # 1. Response Time Comparison (Mean & p99, log scale)
        p_mean = _SvgPanel(
            0, 0, 560, 400,
            f"Mean Response Time R_mean ({conf_pct}% CI)",
            "Arrival rate lambda (req/s)",
            "Response time (ms, log scale)",
            log_y=True,
        )
        p_p99 = _SvgPanel(
            560, 0, 560, 400,
            f"Tail Response Time R_p99 ({conf_pct}% CI)",
            "Arrival rate lambda (req/s)",
            "p99 response time (ms, log scale)",
            log_y=True,
        )
        for idx, mech in enumerate(mech_order):
            label, color, marker = _mech_style(mech, idx, mechs_cfg)
            mrows = sorted([r for r in rows if r["mechanism"] == mech], key=lambda x: x["rate"])
            xs = [r["rate"] for r in mrows]
            p_mean.add_line(
                xs,
                [_to_float(r["lat_mean_mean"]) * 1000.0 for r in mrows],
                [_to_float(r["lat_mean_ci_hw"]) * 1000.0 if r["lat_mean_ci_hw"] is not None else None for r in mrows],
                label, color, marker,
            )
            p_p99.add_line(
                xs,
                [_to_float(r["lat_p99_mean"]) * 1000.0 for r in mrows],
                [_to_float(r["lat_p99_ci_hw"]) * 1000.0 if r["lat_p99_ci_hw"] is not None else None for r in mrows],
                label, color, marker,
            )
        for p in (p_mean, p_p99):
            p.add_vline(cap1, f"1/S={cap1:g}", "#6b7280")
            if max_c > 1:
                p.add_vline(cap_c, f"{max_c}/S={cap_c:g}", "#6b7280")

        stem = charts_dir / f"01_compare_latency_{wl_tag}"
        if "svg" in formats:
            written.append(_write_svg_figure(
                stem.with_suffix(".svg"), 1120, 400,
                f"Mechanism Comparison: Response Time vs Load (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                f"Replication means with {conf_pct}% Student-t CIs; overload points (rho >= 1) are finite-horizon intervals",
                [p_mean, p_p99], is_synthetic=is_synthetic,
            ))
        written.extend(_render_matplotlib_figure(
            stem, formats, 2, 1,
            f"Mechanism Comparison: Response Time vs Load (S={cpu_ms:g} ms, D={io_ms:g} ms)",
            f"Replication means with {conf_pct}% Student-t CIs; overload points are finite-horizon intervals",
            [p_mean, p_p99], is_synthetic=is_synthetic,
        ))

        # 2. Throughput & Failure Rate Comparison
        p_x = _SvgPanel(
            0, 0, 560, 400,
            f"Throughput X ({conf_pct}% CI)",
            "Arrival rate lambda (req/s)",
            "Throughput X (req/s)",
            log_y=False,
        )
        p_x.y_min_bound = 0.0
        p_f = _SvgPanel(
            560, 0, 560, 400,
            f"Failure / Timeout Rate ({conf_pct}% CI)",
            "Arrival rate lambda (req/s)",
            "Failed requests (%)",
            log_y=False,
        )
        p_f.y_min_bound = 0.0
        p_f.y_max_bound = 100.0
        p_x.add_identity_line("Ideal X = lambda", "#9ca3af")
        p_x.add_vline(cap1, f"1/S={cap1:g}", "#6b7280")
        if max_c > 1:
            p_x.add_vline(cap_c, f"{max_c}/S={cap_c:g}", "#6b7280")
        for idx, mech in enumerate(mech_order):
            label, color, marker = _mech_style(mech, idx, mechs_cfg)
            mrows = sorted([r for r in rows if r["mechanism"] == mech], key=lambda x: x["rate"])
            xs = [r["rate"] for r in mrows]
            p_x.add_line(
                xs,
                [_to_float(r["throughput_rps_mean"]) for r in mrows],
                [_to_float(r["throughput_rps_ci_hw"]) if r["throughput_rps_ci_hw"] is not None else None for r in mrows],
                label, color, marker,
            )
            p_f.add_line(
                xs,
                [_to_float(r["fail_rate_pct_mean"]) for r in mrows],
                [_to_float(r["fail_rate_pct_ci_hw"]) if r["fail_rate_pct_ci_hw"] is not None else None for r in mrows],
                label, color, marker,
            )

        stem = charts_dir / f"02_compare_throughput_failures_{wl_tag}"
        if "svg" in formats:
            written.append(_write_svg_figure(
                stem.with_suffix(".svg"), 1120, 400,
                f"Mechanism Comparison: Throughput & Failures (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                f"Window-completion throughput X and failed/timed-out request share with {conf_pct}% Student-t CIs",
                [p_x, p_f], is_synthetic=is_synthetic,
            ))
        written.extend(_render_matplotlib_figure(
            stem, formats, 2, 1,
            f"Mechanism Comparison: Throughput & Failures (S={cpu_ms:g} ms, D={io_ms:g} ms)",
            f"Window-completion throughput X and failed/timed-out request share with {conf_pct}% Student-t CIs",
            [p_x, p_f], is_synthetic=is_synthetic,
        ))

        # 3. CPU Utilization Comparison (U_cpu in cores, matching report Appendix A & Fig. 13.2)
        p_cpu = _SvgPanel(
            0, 0, 760, 410,
            f"CPU Cores Used U_cpu ({conf_pct}% CI)",
            "Arrival rate lambda (req/s)",
            "CPU use U_cpu (cores)",
            log_y=False,
        )
        p_cpu.y_min_bound = 0.0
        p_cpu.add_hline(1.0, "1 core", "#6b7280")
        if max_c > 1:
            p_cpu.add_hline(float(max_c), f"{max_c} cores", "#6b7280")
        # Theoretical busy-wait demand line U = lambda * S (capped at max_c)
        all_rates = sorted({float(r["rate"]) for r in rows})
        if all_rates and cpu_ms > 0:
            p_cpu.add_line(
                all_rates,
                [min(float(max_c), rt * cpu_ms / 1000.0) for rt in all_rates],
                None,
                "Busy-wait demand lambda*S",
                "#6b7280",
                marker="o",
                dashed=True,
                hollow=True,
            )
        for idx, mech in enumerate(mech_order):
            label, color, marker = _mech_style(mech, idx, mechs_cfg)
            mrows = sorted([r for r in rows if r["mechanism"] == mech], key=lambda x: x["rate"])
            p_cpu.add_line(
                [r["rate"] for r in mrows],
                [_to_float(r["cpu_service_mean"]) / 100.0 for r in mrows],
                [_to_float(r["cpu_service_ci_hw"]) / 100.0 if r["cpu_service_ci_hw"] is not None else None for r in mrows],
                label, color, marker,
            )

        stem = charts_dir / f"03_compare_cpu_{wl_tag}"
        if "svg" in formats:
            written.append(_write_svg_figure(
                stem.with_suffix(".svg"), 760, 410,
                f"Mechanism Comparison: CPU Use U_cpu (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                "Average CPU cores used by service process (cpu_pid / 100); dashed line = busy-wait demand lambda*S",
                [p_cpu], is_synthetic=is_synthetic,
            ))
        written.extend(_render_matplotlib_figure(
            stem, formats, 1, 1,
            f"Mechanism Comparison: CPU Use U_cpu (S={cpu_ms:g} ms, D={io_ms:g} ms)",
            "Process CPU cores (cpu_pid / 100); dashed = lambda*S",
            [p_cpu], is_synthetic=is_synthetic,
        ))

        # 4. Validation Grid: Simulation vs Measured (per mechanism, R_mean, X, U_cpu)
        cmp_rows = by_wl_cmp.get((cpu_ms, io_ms), [])
        if cmp_rows:
            cmp_mechs = [m for m in mech_order if any(r["mechanism"] == m for r in cmp_rows)]
            ncols = max(1, len(cmp_mechs))
            pw, ph = 390, 310
            val_panels: List[_SvgPanel] = []

            metric_specs = [
                ("lat_mean", 1000.0, "Mean latency R (ms)", True),
                ("throughput_rps", 1.0, "Throughput X (req/s)", False),
                ("cpu_service", 0.01, "CPU use U_cpu (cores)", False),
            ]
            for r_idx, (mkey, scale, ylabel, log_y) in enumerate(metric_specs):
                for c_idx, mech in enumerate(cmp_mechs):
                    label, color, marker = _mech_style(mech, c_idx, mechs_cfg)
                    v_status = verdicts.get(mech, {}).get("verdict", "")
                    title = f"{label} [{v_status}]" if r_idx == 0 else f"{label} — {ylabel}"
                    panel = _SvgPanel(
                        c_idx * pw, r_idx * ph, pw, ph,
                        title,
                        "Arrival rate lambda (req/s)",
                        ylabel,
                        log_y=log_y,
                    )
                    if not log_y:
                        panel.y_min_bound = 0.0
                    mrows = sorted([r for r in cmp_rows if r["mechanism"] == mech], key=lambda x: x["rate"])
                    xs = [r["rate"] for r in mrows]
                    c_serv = int(mrows[0]["servers_c"])
                    sat = c_serv * 1000.0 / cpu_ms if cpu_ms > 0 else math.nan
                    panel.add_vline(sat, f"c/S={sat:g}", "#9ca3af")
                    panel.add_line(
                        xs,
                        [_to_float(r[f"{mkey}_meas_mean"]) * scale for r in mrows],
                        [_to_float(r[f"{mkey}_meas_ci_hw"]) * scale if r[f"{mkey}_meas_ci_hw"] is not None else None for r in mrows],
                        "Measured", color, marker, dashed=False, hollow=False,
                    )
                    panel.add_line(
                        xs,
                        [_to_float(r[f"{mkey}_sim_mean"]) * scale for r in mrows],
                        [_to_float(r[f"{mkey}_sim_ci_hw"]) * scale if r[f"{mkey}_sim_ci_hw"] is not None else None for r in mrows],
                        "Simulated", "#111827", "D", dashed=True, hollow=True,
                    )
                    val_panels.append(panel)

            stem = charts_dir / f"04_validation_sim_vs_measured_{wl_tag}"
            if "svg" in formats:
                written.append(_write_svg_figure(
                    stem.with_suffix(".svg"), ncols * pw, 3 * ph,
                    f"Model Validation: BkiTevSim Simulation vs Real Measurements (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                    f"Solid markers = Measured ({conf_pct}% CI); Dashed open diamonds = Simulated ({conf_pct}% CI); Vertical line = nominal c/S",
                    val_panels, is_synthetic=is_synthetic,
                ))
            written.extend(_render_matplotlib_figure(
                stem, formats, ncols, 3,
                f"Model Validation: BkiTevSim vs Measured (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                f"Solid = Measured ({conf_pct}% CI), Dashed = Simulated ({conf_pct}% CI)",
                val_panels, is_synthetic=is_synthetic,
            ))

            # 5. Relative Error Profile in Stable Regime (rho < 1)
            stable_cmp = [r for r in cmp_rows if r["regime"] == "stable"]
            if stable_cmp:
                vc = cfg.get("validation_criteria", {})
                tol_lat = float(vc.get("max_lat_mean_rel_err_pct", 15.0))
                tol_x = float(vc.get("max_throughput_rel_err_pct", 10.0))
                tol_cpu = float(vc.get("max_cpu_rel_err_pct", 15.0))

                err_panels: List[_SvgPanel] = []
                pw_e, ph_e = 420, 380
                for c_idx, mech in enumerate(cmp_mechs):
                    label, _, _ = _mech_style(mech, c_idx, mechs_cfg)
                    mrows = sorted([r for r in stable_cmp if r["mechanism"] == mech], key=lambda x: x["rate"])
                    if not mrows:
                        continue
                    ep = _SvgPanel(
                        len(err_panels) * pw_e, 0, pw_e, ph_e,
                        f"{label} (stable points)",
                        "Offered rate lambda (req/s)",
                        "Signed relative error (Sim - Meas) / Meas (%)",
                        log_y=False,
                    )
                    cats = [f"r={r['rate']:g}" for r in mrows]
                    ep.add_hband(-tol_lat, tol_lat, "#2ca02c")
                    ep.add_hline(tol_x, f"+{tol_x:g}% (X tol)", "#d97706")
                    ep.add_hline(-tol_x, f"-{tol_x:g}% (X tol)", "#d97706")
                    ep.add_bar_group(cats, [_to_float(r["lat_mean_rel_err_signed_pct"]) for r in mrows], f"R_mean (tol ±{tol_lat:g}%)", "#1f77b4")
                    ep.add_bar_group(cats, [_to_float(r["throughput_rps_rel_err_signed_pct"]) for r in mrows], f"Throughput X (tol ±{tol_x:g}%)", "#ff7f0e")
                    ep.add_bar_group(cats, [_to_float(r["cpu_service_rel_err_signed_pct"]) for r in mrows], f"U_cpu (tol ±{tol_cpu:g}%)", "#2ca02c")
                    err_panels.append(ep)

                if err_panels:
                    stem = charts_dir / f"05_validation_rel_error_{wl_tag}"
                    if "svg" in formats:
                        written.append(_write_svg_figure(
                            stem.with_suffix(".svg"), len(err_panels) * pw_e, ph_e,
                            f"Validation Relative Error Profile — Stable Regime (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                            f"Signed error = 100*(Sim-Meas)/Meas; green band = ±{tol_lat:g}% (R, U_cpu), dashed orange = ±{tol_x:g}% (X)",
                            err_panels, is_synthetic=is_synthetic,
                        ))
                    written.extend(_render_matplotlib_figure(
                        stem, formats, len(err_panels), 1,
                        f"Validation Relative Error — Stable Regime (S={cpu_ms:g} ms, D={io_ms:g} ms)",
                        f"Signed relative error (%) across stable points (rho < 1); green band = ±{tol_lat:g}% (R, U_cpu), dashed = ±{tol_x:g}% (X)",
                        err_panels, is_synthetic=is_synthetic,
                        share_y=True,
                        shared_legend_top=True,
                    ))

    # 6. Workload Effect Chart (CPU-only vs I/O-heavy across mechanisms)
    workloads = sorted(by_wl_meas.keys())
    if len(workloads) >= 2 and mech_order:
        pw_w, ph_w = 390, 380
        wl_panels: List[_SvgPanel] = []
        wl_colors = ["#1f77b4", "#d62728", "#9467bd", "#8c564b"]
        for c_idx, mech in enumerate(mech_order):
            label, _, _ = _mech_style(mech, c_idx, mechs_cfg)
            wp = _SvgPanel(
                c_idx * pw_w, 0, pw_w, ph_w,
                f"{label} (stable regime)",
                "Arrival rate lambda (req/s)",
                "Mean response time R_mean (ms)",
                log_y=False,
            )
            wp.y_min_bound = 0.0
            for wi, (cpu_ms, io_ms) in enumerate(workloads):
                mrows = sorted(
                    [r for r in by_wl_meas[(cpu_ms, io_ms)] if r["mechanism"] == mech and r["regime"] == "stable"],
                    key=lambda x: x["rate"],
                )
                if not mrows:
                    continue
                wp.add_line(
                    [r["rate"] for r in mrows],
                    [_to_float(r["lat_mean_mean"]) * 1000.0 for r in mrows],
                    [_to_float(r["lat_mean_ci_hw"]) * 1000.0 if r["lat_mean_ci_hw"] is not None else None for r in mrows],
                    f"S={cpu_ms:g}ms, D={io_ms:g}ms",
                    wl_colors[wi % len(wl_colors)],
                    DEFAULT_MARKERS[wi % len(DEFAULT_MARKERS)],
                )
            wl_panels.append(wp)

        stem = charts_dir / "06_workload_effect_cpu_vs_io"
        if "svg" in formats:
            written.append(_write_svg_figure(
                stem.with_suffix(".svg"), len(wl_panels) * pw_w, ph_w,
                "Workload Effect: CPU-Only vs I/O-Heavy Response Time (Stable Regime)",
                "Compares non-blocking I/O impact across mechanisms; excess above (R_D0 + D) exposes post-I/O contention",
                wl_panels, is_synthetic=is_synthetic,
            ))
        written.extend(_render_matplotlib_figure(
            stem, formats, len(wl_panels), 1,
            "Workload Effect: CPU-Only vs I/O-Heavy Response Time (Stable Regime)",
            "Stable operating points (nominal rho < 1; shared Y-axis from 0 ms)",
            wl_panels, is_synthetic=is_synthetic,
            share_y=True,
        ))

    return written
