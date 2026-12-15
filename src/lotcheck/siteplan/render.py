"""Draw a one-page preliminary site plan PDF from a SitePlan + the lot report (matplotlib, vector PDF)."""

from __future__ import annotations

import datetime as dt
import math
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Patch, PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from shapely.geometry import box  # noqa: E402

from .geometry import KIND_LABEL, SitePlan, _num, parts_of  # noqa: E402

matplotlib.rcParams["pdf.fonttype"] = 42  # embed TrueType so text is selectable/extractable
matplotlib.rcParams["font.family"] = "DejaVu Sans"
matplotlib.rcParams["hatch.linewidth"] = 0.5

BANNER = ("PRELIMINARY — NOT FOR CONSTRUCTION — based on public GIS data, not a survey; "
          "verify with a licensed surveyor and Portland Permitting & Inspections")

PAPER = {"letter": (11.0, 8.5), "tabloid": (17.0, 11.0)}
# Engineering scales, feet per inch.
SCALES = (5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200, 300, 400, 500, 1000)

C_LOT = "#111111"
C_SETBACK = "#c0392b"
C_BUILDABLE = "#b9e4c1"
C_BUILDABLE_EDGE = "#2e8b57"
C_BLDG = "#d9d9d9"
C_ADU = "#f5b041"
C_ADU_EDGE = "#a04000"
C_DIM = "#1f4e79"
OVERLAY_STYLE = {
    "historic": ("#7d3c98", "xx"),
    "flood": ("#2874a6", "..."),
    "shoreland": ("#117a65", "\\\\\\"),
    "resource_protection": ("#1e8449", "++"),
    "island": ("#7f8c8d", "--"),
}

STATUS_MARK = {"have": "[x]", "needed": "[ ]", "unknown": "[?]", "blocker": "[!]"}


# ----------------------------------------------------------------------------- small helpers


def _fmt_ft(v: float) -> str:
    return f"{v:,.1f}'"


def _fmt_sf(v) -> str:
    v = _num(v)
    return "n/a" if v is None else f"{v:,.0f} sf"


def _readable_angle(dir_deg: float) -> float:
    """Text rotation (matplotlib degrees CCW from +x) for a line with compass direction dir_deg."""
    ang = 90.0 - dir_deg
    ang = ((ang + 180) % 360) - 180
    if ang > 90:
        ang -= 180
    elif ang < -90:
        ang += 180
    return ang


def _poly_path(geom) -> MPath | None:
    verts, codes = [], []
    for p in parts_of(geom):
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            if len(c) < 3:
                continue
            verts += c
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
    return MPath(verts, codes) if verts else None


def _draw_poly(ax, geom, **kw):
    path = _poly_path(geom)
    if path is not None:
        ax.add_patch(PathPatch(path, **kw))


def _short_cite(c) -> str | None:
    if not isinstance(c, dict):
        return None
    sec = (c.get("code_section") or "").strip()
    if not sec:
        return None
    sec = sec.replace("Portland City Code ", "").replace("Ch. 14, ", "§ ").replace("Sec. ", "")
    if len(sec) > 48:
        sec = sec[:46].rstrip(" ,;") + "…"
    v = c.get("verification")
    if v and v != "primary_text":
        sec += f" [{v}]"
    return sec


def _find_cites(report: dict, *needles: str) -> list[dict]:
    ans = report.get("answers") or {}
    out = []
    for k in ("where", "can_i"):
        for c in (ans.get(k) or {}).get("citations") or []:
            rid = (c or {}).get("rule_id") or ""
            if any(n in rid for n in needles) and c not in out:
                out.append(c)
    return out


def _cite_text(cites: list[dict]) -> str:
    parts = [s for s in (_short_cite(c) for c in cites) if s]
    seen = []
    for p in parts:
        if p not in seen:
            seen.append(p)
    return "; ".join(seen[:2]) if seen else "citation not in report — verify"


# ----------------------------------------------------------------------------- text panel


class Panel:
    """Writes wrapped text top-down in a figure region (inches); truncates gracefully when full."""

    def __init__(self, fig, x, y_top, width, y_bottom, base_size):
        self.fig, self.x, self.y, self.w, self.y_bottom, self.fs = fig, x, y_top, width, y_bottom, base_size
        self.W, self.H = fig.get_size_inches()
        self.full = False

    def _chars(self, size):
        return max(20, int(self.w * 72 / (size * 0.56)))

    def text(self, s, size=None, bold=False, color="black", indent=0.0, gap=0.0, wrap=True, max_lines=None):
        if self.full:
            return False
        size = size or self.fs
        lh = size * 1.28 / 72
        width_chars = self._chars(size) - int(indent * 72 / (size * 0.56))
        lines = textwrap.wrap(s, width_chars, subsequent_indent="  ") if wrap else [s]
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1][: max(0, width_chars - 1)].rstrip() + "…"
        self.y -= gap
        for ln in lines or [""]:
            if self.y - lh < self.y_bottom:
                self.fig.text((self.x + indent) / self.W, self.y / self.H - lh / self.H, "… (more in the online report)",
                              fontsize=size, color="#555", va="bottom")
                self.full = True
                return False
            self.y -= lh
            self.fig.text((self.x + indent) / self.W, self.y / self.H, ln, fontsize=size,
                          fontweight="bold" if bold else "normal", color=color, va="bottom")
        return True

    def heading(self, s):
        self.text(s.upper(), size=self.fs + 1, bold=True, color="#1f3a5f", gap=self.fs * 0.6 / 72)

    def rule(self):
        if self.full:
            return
        self.y -= 0.04
        self.fig.add_artist(plt.Line2D([self.x / self.W, (self.x + self.w) / self.W], [self.y / self.H] * 2,
                                       color="#999", lw=0.5))


# ----------------------------------------------------------------------------- plan drawing


def _choose_scale(plan: SitePlan, w_in: float, h_in: float):
    minx, miny, maxx, maxy = plan.lot.bounds
    # Leave ~0.6 in on each side for dimension and street labels, plus room for north arrow / scale bar.
    need = max((maxx - minx) / (w_in - 1.3), (maxy - miny) / (h_in - 1.6))
    scale = next((s for s in SCALES if s >= need), math.ceil(need / 100) * 100)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    return scale, (cx - w_in * scale / 2, cx + w_in * scale / 2), (cy - h_in * scale / 2, cy + h_in * scale / 2)


def _outward_normal(plan: SitePlan, run, dist):
    """Unit normal (dx, dy) at the run's midpoint pointing out of the lot."""
    mx, my = run.midpoint
    t = math.radians(run.tangent_at_mid())
    tx, ty = math.sin(t), math.cos(t)  # compass dir -> x,y
    for nx, ny in ((ty, -tx), (-ty, tx)):
        from shapely.geometry import Point

        if not plan.lot.buffer(0.01).contains(Point(mx + nx * dist, my + ny * dist)):
            return nx, ny
    return ty, -tx


def _dim_line(ax, p0, p1, text, size, color=C_DIM, rotate=True, offset_text=0.0):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="<|-|>", mutation_scale=6, lw=0.7, color=color,
                                 shrinkA=0, shrinkB=0, zorder=9))
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    ang = 0
    if rotate:
        d = math.degrees(math.atan2(p1[0] - p0[0], p1[1] - p0[1])) % 360
        ang = _readable_angle(d)
    ax.text(mx, my, text, fontsize=size, color=color, ha="center", va="center", rotation=ang, zorder=10,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))


def _draw_plan(ax, plan: SitePlan, report: dict, scale: float, fs: float):
    ft_per_pt = scale / 72.0  # feet represented by one typographic point on paper

    # Overlays (behind everything)
    for o in plan.overlays:
        if o.geom is None:
            continue
        color, hatch = OVERLAY_STYLE.get(o.type, ("#555555", "//"))
        xl, yl = ax.get_xlim(), ax.get_ylim()
        g = o.geom.intersection(box(xl[0], yl[0], xl[1], yl[1]))
        _draw_poly(ax, g, facecolor="none", edgecolor=color, hatch=hatch, lw=0.6, alpha=0.55, zorder=1)

    # Buildable area
    if plan.buildable is not None:
        _draw_poly(ax, plan.buildable, facecolor=C_BUILDABLE, edgecolor=C_BUILDABLE_EDGE, lw=0.8, zorder=2)

    # Setback envelope (dashed)
    if plan.setback_envelope is not None:
        for p in parts_of(plan.setback_envelope):
            for ring in [p.exterior, *p.interiors]:
                xs, ys = ring.xy
                ax.plot(xs, ys, color=C_SETBACK, lw=0.9, ls=(0, (6, 3)), zorder=4)

    # Lot boundary
    for p in plan.parts:
        xs, ys = p.exterior.xy
        ax.plot(xs, ys, color=C_LOT, lw=1.8, zorder=6, solid_joinstyle="miter")
    for r in plan.runs:
        if r.is_street:
            xs, ys = r.line.xy
            ax.plot(xs, ys, color=C_LOT, lw=3.6, zorder=6, solid_capstyle="butt")

    # Existing buildings
    for i, b in enumerate(plan.buildings):
        _draw_poly(ax, b.geom, facecolor=C_BLDG, edgecolor="#333", hatch="////", lw=0.9, zorder=5)
        name = "EXISTING HOUSE" if b is plan.principal else "EXISTING BLDG"
        fp = b.footprint_sqft if b.footprint_sqft is not None else b.geom.area
        rp = b.geom.representative_point()
        minx, miny, maxx, maxy = b.geom.bounds
        small = min(maxx - minx, maxy - miny) / scale < 0.45
        ax.text(rp.x, rp.y, f"{name}\n{fp:,.0f} sf" if not small else f"{fp:,.0f} sf", fontsize=fs - (1.5 if small else 0.5),
                ha="center", va="center", zorder=11, color="#111",
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#888", lw=0.4, alpha=0.9))

    # Lot line dimensions + street labels
    for r in plan.runs:
        if r.length < 2.5:
            continue
        on_paper_in = r.length / scale
        mx, my = r.midpoint
        off_ft = 9 * ft_per_pt
        nx, ny = _outward_normal(plan, r, off_ft)
        ang = _readable_angle(r.tangent_at_mid() if r.curved else r.chord_dir)
        txt = f"{r.length:,.1f}'" if not r.curved else f"{r.length:,.1f}' (curve)"
        size = fs if on_paper_in > 0.6 else fs - 1.5
        ax.text(mx + nx * off_ft, my + ny * off_ft, txt, fontsize=size, ha="center", va="center", rotation=ang,
                color="#000", zorder=12, bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none", alpha=0.8))
        if r.is_street:
            soff = 24 * ft_per_pt
            label = (r.street or "STREET") + (" (inferred)" if r.inferred else "")
            ax.text(mx + nx * soff, my + ny * soff, f"{label} — {KIND_LABEL[r.kind]} lot line".upper(),
                    fontsize=fs + 0.5, fontweight="bold", ha="center", va="center", rotation=ang, color="#444",
                    zorder=12)

    # Setback callouts (inside, on the longest run of each kind/part)
    done = set()
    for r in sorted(plan.runs, key=lambda r: -r.length):
        sb = r.setback_ft
        if not sb or r.curved or r.length / scale < 0.5:
            continue
        key = (r.part, r.kind, sb)
        if key in done:
            continue
        done.add(key)
        mx, my = r.midpoint
        nx, ny = _outward_normal(plan, r, 1.0)
        ix, iy = -nx, -ny
        # shift along the run a bit so it does not sit on the length label
        t = math.radians(r.chord_dir)
        tx, ty = math.sin(t), math.cos(t)
        sx, sy = mx + tx * r.length * 0.22, my + ty * r.length * 0.22
        _dim_line(ax, (sx, sy), (sx + ix * sb, sy + iy * sb), "", fs - 1.5, color=C_SETBACK)
        lab = f"{sb:g}' {KIND_LABEL.get(r.kind, '')} setback"
        tdist = sb + 7 * ft_per_pt
        ax.text(sx + ix * tdist, sy + iy * tdist, lab, fontsize=fs - 0.8, color=C_SETBACK, ha="center",
                va="center", rotation=_readable_angle(r.chord_dir), zorder=12,
                bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none", alpha=0.75))

    # Proposed ADU
    adu = plan.adu
    if adu is not None:
        _draw_poly(ax, adu.geom, facecolor=C_ADU, edgecolor=C_ADU_EDGE, lw=1.4, zorder=7)
        c = adu.geom.centroid
        rot = adu.angle_deg
        rot = ((rot + 90) % 180) - 90
        ax.text(c.x, c.y, f"PROPOSED ADU\n{adu.width_ft:.0f}' x {adu.depth_ft:.0f}'\n{adu.area_sqft:,.0f} sf",
                fontsize=fs - 0.5 if min(adu.width_ft, adu.depth_ft) / scale > 0.5 else fs - 2, ha="center",
                va="center", fontweight="bold", color="#4a2300", zorder=12, rotation=rot if abs(rot) < 60 else 0)
        for d in adu.lot_line_distances[:2]:
            if d.distance_ft < 0.5:
                continue
            _dim_line(ax, d.p_from, d.p_to, f"{d.distance_ft:.1f}'", fs - 1, color=C_DIM)
        if adu.house_line is not None and adu.house_line.distance_ft > 0.5:
            _dim_line(ax, adu.house_line.p_from, adu.house_line.p_to,
                      f"{adu.house_line.distance_ft:.1f}' to house", fs - 1, color="#6c3483")
    elif plan.adu_note:
        ax.text(0.02, 0.98, textwrap.fill(plan.adu_note, 44), transform=ax.transAxes, fontsize=fs + 1,
                ha="left", va="top", color=C_SETBACK, fontweight="bold", zorder=13,
                bbox=dict(boxstyle="round,pad=0.4", fc="white", ec=C_SETBACK, lw=1, alpha=0.92))


def _north_arrow(fig, x_in, y_in, W, H, size_in=0.55):
    ax = fig.add_axes([x_in / W, y_in / H, size_in / W, size_in * 1.4 / H])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.4)
    ax.axis("off")
    ax.fill([0.5, 0.25, 0.5], [1.1, 0.3, 0.5], color="black")
    ax.fill([0.5, 0.75, 0.5], [1.1, 0.3, 0.5], facecolor="white", edgecolor="black", lw=0.8)
    ax.text(0.5, 1.22, "N", ha="center", va="center", fontsize=11, fontweight="bold")
    ax.text(0.5, 0.12, "grid north", ha="center", va="center", fontsize=5.5, color="#444")


def _scale_bar(fig, x_in, y_in, W, H, scale, fs):
    nice = [5, 10, 20, 25, 40, 50, 100, 200, 250, 500, 1000]
    target = scale * 1.6
    total = min(nice, key=lambda n: abs(n - target))
    seg = total / 4
    length_in = total / scale
    ax = fig.add_axes([x_in / W, y_in / H, (length_in + 0.6) / W, 0.42 / H])
    ax.set_xlim(0, total + 0.6 * scale)
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i in range(4):
        ax.add_patch(Rectangle((i * seg, 0.45), seg, 0.18, facecolor="black" if i % 2 == 0 else "white",
                               edgecolor="black", lw=0.6))
    for i in range(5):
        ax.text(i * seg, 0.75, f"{i * seg:g}", ha="center", va="bottom", fontsize=fs - 1)
    ax.text(total + 0.08 * scale, 0.54, "ft", ha="left", va="center", fontsize=fs - 1)
    ax.text(0, 0.1, f'SCALE 1" = {scale:g}\'  (at 100% print size)', ha="left", va="bottom", fontsize=fs - 1)


# ----------------------------------------------------------------------------- page


def render_pdf(plan: SitePlan, report: dict, out_path, paper: str = "letter", generated_on: dt.date | None = None):
    W, H = PAPER[paper]
    k = W / 11.0  # scale typography for tabloid
    fs = 7.0 * min(k, 1.25)
    fig = plt.figure(figsize=(W, H))
    margin = 0.3

    # Banner
    bh = 0.58 * min(k, 1.2)
    fig.add_artist(Rectangle((margin / W, (H - margin - bh) / H), (W - 2 * margin) / W, bh / H,
                             transform=fig.transFigure, facecolor="#c0392b", edgecolor="#7b241c", lw=1.2))
    head, tail = BANNER.split(" — based", 1)
    fig.text(0.5, (H - margin - bh * 0.32) / H, head, ha="center", va="center", color="white",
             fontsize=13 * min(k, 1.3), fontweight="bold")
    fig.text(0.5, (H - margin - bh * 0.74) / H, "based" + tail, ha="center", va="center", color="white",
             fontsize=8.5 * min(k, 1.3), fontweight="bold")

    panel_w = 3.35 * min(k, 1.35)
    gap = 0.15
    plan_x0, plan_y0 = margin, margin
    plan_w = W - 2 * margin - panel_w - gap
    plan_h = H - 2 * margin - bh - gap
    ax = fig.add_axes([plan_x0 / W, plan_y0 / H, plan_w / W, plan_h / H])
    ax.set_aspect("equal")
    scale, xl, yl = _choose_scale(plan, plan_w, plan_h)
    ax.set_xlim(*xl)
    ax.set_ylim(*yl)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(0.8)
    _draw_plan(ax, plan, report, scale, fs)
    _north_arrow(fig, plan_x0 + plan_w - 0.75, plan_y0 + plan_h - 0.95, W, H)
    _scale_bar(fig, plan_x0 + 0.12, plan_y0 + 0.08, W, H, scale, fs)

    # Right panel
    px = W - margin - panel_w
    top = H - margin - bh - gap
    tb_h = 1.55 * min(k, 1.2)
    _right_panel(fig, plan, report, px, top, panel_w, margin + tb_h + 0.1, fs, scale, paper)
    _title_block(fig, plan, report, px, margin, panel_w, tb_h, fs, generated_on)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"Title": f"Preliminary site plan — {report.get('address') or report.get('lot_id')}",
            "Subject": BANNER, "Creator": "Lot Check Portland (lotcheck.siteplan)"}
    fig.savefig(out_path, format="pdf", metadata=meta)
    plt.close(fig)
    return out_path


def _legend_handles(plan: SitePlan):
    h = [
        (plt.Line2D([], [], color=C_LOT, lw=1.8), "Lot line (GIS parcel; heavy = street)"),
        (plt.Line2D([], [], color=C_SETBACK, lw=0.9, ls=(0, (6, 3))), "Setback line"),
        (Patch(facecolor=C_BUILDABLE, edgecolor=C_BUILDABLE_EDGE), "Buildable area (detached ADU)"),
        (Patch(facecolor=C_BLDG, edgecolor="#333", hatch="////"), "Existing building (footprint)"),
        (Patch(facecolor=C_ADU, edgecolor=C_ADU_EDGE), "Proposed ADU (illustrative)"),
    ]
    seen = set()
    for o in plan.overlays:
        if o.geom is None or o.type in seen:
            continue
        seen.add(o.type)
        color, hatch = OVERLAY_STYLE.get(o.type, ("#555555", "//"))
        h.append((Patch(facecolor="none", edgecolor=color, hatch=hatch), f"{o.type.replace('_', ' ').title()} overlay"))
    return h


def _right_panel(fig, plan: SitePlan, report: dict, x, top, w, bottom, fs, scale, paper):
    W, H = fig.get_size_inches()
    handles = _legend_handles(plan)
    leg_h = (len(handles) * fs * 1.55 + 10) / 72
    leg = fig.legend([h for h, _ in handles], [t for _, t in handles], loc="upper left",
                     bbox_to_anchor=(x / W, top / H), fontsize=fs, frameon=True, title="LEGEND",
                     title_fontsize=fs + 0.5, alignment="left", borderaxespad=0, handlelength=2.2)
    leg.get_frame().set_linewidth(0.5)

    p = Panel(fig, x, top - leg_h - 0.12, w, bottom, fs)
    ans = report.get("answers") or {}
    where = ans.get("where") or {}
    can_i = ans.get("can_i") or {}
    sb = where.get("setbacks_ft") or {}

    p.heading("Key code values (from report — verify)")
    zone = report.get("zone") or {}
    p.text(f"Zone {zone.get('code') or 'unknown'}: {_cite_text([zone.get('citation')] if zone.get('citation') else [])}")
    sbs = ", ".join(f"{KIND_LABEL.get(kk, kk)} {_num(v):g}'" for kk, v in sb.items() if _num(v) is not None)
    p.text(f"Setbacks (ADU): {sbs or 'not in report'} — {_cite_text(_find_cites(report, 'setback'))}")
    mh = _num(where.get("max_height_ft"))
    p.text(f"Max height (detached ADU): {f'{mh:g} ft' if mh is not None else 'not in report'} — "
           f"{_cite_text(_find_cites(report, 'height'))}")
    est = " (estimate: floor area not in our data)" if where.get("max_adu_size_is_estimate") else ""
    p.text(f"Max ADU size: {_fmt_sf(where.get('max_adu_size_sqft'))}{est} — {_cite_text(_find_cites(report, 'adu_max_size'))}")
    p.text(f"Max ADU footprint that fits: {_fmt_sf(where.get('max_adu_footprint_sqft'))}; buildable area "
           f"{_fmt_sf(where.get('buildable_area_sqft'))}")
    cov = _num(where.get("max_lot_coverage_pct"))
    cov_s = f"{cov:g}%" if cov is not None else "not in report"
    if where.get("max_lot_coverage_applies_to_adu") is False:
        cov_s += " (detached ADU exempt)"
    p.text(f"Lot coverage max: {cov_s} — {_cite_text(_find_cites(report, 'coverage'))}")
    osa = _num((where.get("footprint_terms") or {}).get("open_space_allowance_sqft"))
    os_c = _find_cites(report, "open_space")
    if osa is not None or os_c:
        p.text(f"Landscaped open space: {'allowance ' + _fmt_sf(osa) if osa is not None else 'min. applies'} — "
               f"{_cite_text(os_c)}")
    ma, mt = can_i.get("max_adus"), can_i.get("max_total_units")
    p.text(f"Units allowed: {ma if ma is not None else 'not determined'} ADU(s), "
           f"{mt if mt is not None else 'not determined'} units total — "
           f"{_cite_text(_find_cites(report, 'max_count', 'units_per_lot'))}")

    adu = plan.adu
    p.heading("Proposed ADU (illustrative)")
    if adu is not None:
        dists = "; ".join(f"{d.distance_ft:.1f}' to {d.label}" for d in adu.lot_line_distances[:3])
        p.text(f"{adu.width_ft:.0f}' x {adu.depth_ft:.0f}' = {adu.area_sqft:,.0f} sf (cap {adu.cap_sqft:,.0f} sf). "
               f"{dists}." + (f" {adu.house_distance_ft:.1f}' to house." if adu.house_distance_ft is not None else ""))
    else:
        p.text(plan.adu_note or "No ADU drawn.", color=C_SETBACK, bold=True)

    p.heading("Overlays")
    if not plan.overlays:
        p.text("None found in report data (historic, flood, shoreland checked by the engine).")
    for o in plan.overlays:
        drawn = "" if o.geom is not None else " (extent not drawn)"
        p.text(f"{o.type.replace('_', ' ').title()}: {o.name}{drawn} — {o.effect} [{_cite_text([o.citation] if o.citation else [])}]",
               max_lines=3)

    pr = ans.get("permit_readiness")
    p.heading("Permit readiness")
    if not isinstance(pr, dict):
        p.text("Permit readiness checklist not yet available for this lot.")
    else:
        status = pr.get("status") or "unknown"
        p.text(f"Status: {status} — {pr.get('summary') or ''}", bold=True, max_lines=2)
        revs = pr.get("reviews_triggered") or []
        if revs:
            p.text("Reviews triggered:", bold=True)
            for rv in revs:
                rv = rv or {}
                p.text(f"• {rv.get('type') or 'review'}: {rv.get('why') or ''}", indent=0.08, max_lines=2)
        items = pr.get("checklist") or []
        if items:
            p.text("Checklist ([x] have, [ ] needed, [?] unknown, [!] blocker):", bold=True)
            for it in items:
                it = it or {}
                p.text(f"{STATUS_MARK.get(it.get('status'), '[?]')} {it.get('item') or it.get('id') or ''}",
                       indent=0.08, max_lines=2)

    p.heading("Notes")
    base_notes = [
        "Lot lines, buildings and overlays are from City of Portland GIS, drawn in NAD83(HARN) / Maine West (ft). "
        "Dimensions are GIS lengths, not surveyed. Do not scale for construction.",
    ]
    for n in base_notes + plan.notes + list((where.get("caveats") or [])):
        p.text(f"• {n}", max_lines=3)


def _title_block(fig, plan: SitePlan, report: dict, x, y, w, h, fs, generated_on):
    W, H = fig.get_size_inches()
    fig.add_artist(Rectangle((x / W, y / H), w / W, h / H, transform=fig.transFigure, facecolor="#f4f6f7",
                             edgecolor="black", lw=1.0))
    d = generated_on or dt.date.today()
    lot = report.get("lot") or {}
    zone = (report.get("zone") or {}).get("code") or "unknown"
    rows = [
        ("Lot Check Portland", fs + 4, True),
        ("PRELIMINARY SITE PLAN — DETACHED ADU", fs + 0.5, True),
        (str(report.get("address") or "Address unknown"), fs + 2, True),
        (f"Parcel ID: {report.get('parcel_id') or 'n/a'}    Lot ID: {report.get('lot_id') or 'n/a'}", fs, False),
        (f"Zone: {zone}    Lot area: {_fmt_sf(lot.get('area_sqft') or plan.lot_area_sqft)}    "
         f"Frontage: {_fmt_ft(_num(lot.get('frontage_ft'))) if _num(lot.get('frontage_ft')) is not None else 'n/a'}", fs, False),
        (f"Date generated: {d.isoformat()}    Report data: {str(report.get('generated_at') or 'n/a')[:10]}", fs, False),
        ("Sheet SP-1 of 1.  Portland, Maine.  Not a survey.", fs - 0.5, False),
    ]
    if report.get("fixture"):
        rows.insert(3, ("SAMPLE DATA (fixture) — not a real lot report", fs, True))
    cy = y + h - 0.12
    for text, size, bold in rows:
        cy -= size * 1.32 / 72
        fig.text((x + 0.1) / W, cy / H, text, fontsize=size, fontweight="bold" if bold else "normal", va="bottom")
