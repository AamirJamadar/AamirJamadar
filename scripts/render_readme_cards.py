#!/usr/bin/env python3
# Render the profile README's cards as animated SVGs into cards/.
# Live numbers come from data/contributions.json (fetch_contributions.py).
# Run by .github/workflows/update-profile-art.yml after fetch_contributions.py.
import base64
import datetime
import json
import os
import re
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
DOCS = os.path.join(ROOT, "docs")
FONTS = os.path.join(ROOT, "fonts")
PORTRAIT = os.path.join(ROOT, "aamir-ascii.svg")



# ---- brand tokens -----------------------------------------------------------
PAPER = "#f3f3f1"
PAPER_DEEP = "#e2e2de"
INK = "#111111"
INK_SOFT = "#3a3a3c"
MUTED = "#6e6e73"
RULE = "#dcdcd7"
TECH = "#2f55ff"
STUDIO = "#ef3b2d"
LEARN = "#ffc81a"
W = 880  # full card width, GitHub's README column at 100%

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.6s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){.r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}.blue-line,.link-line,.cnt-step,.cnt-final,.sv0,.sv1,.sv2,.sv1 .stat-muted{animation:none!important}.cnt-step{opacity:0!important}.cnt-final{opacity:1!important}}
"""


def font_face(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode(open(os.path.join(FONTS, fn), "rb").read()).decode()
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


GAP = 12          # gap between cards, baked into the SVGs (GitHub's own spacing is uneven)
BOTTOM = 12       # bottom padding per row, matching GAP
COL = W / 3       # each card in a row of three is exactly a third of the column

# Instrument Serif 52px glyph advances so "contributions" stays anchored during count-up
SERIF_52_ADV = {
    "0": 23.92, "1": 12.948, "2": 21.008, "3": 19.292, "4": 20.436,
    "5": 19.864, "6": 21.008, "7": 18.928, "8": 22.516, "9": 20.904,
    ",": 11.284, " ": 8.84,
}


def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM, include_fonts=True, svg_cls=""):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = (font_face(fonts) if include_fonts else "") + BASE_CSS + extra_css
    if os.environ.get("STATIC"):  # preview: show every animation at its idle/end state
        css += (
            ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;opacity:1!important;transform:none!important}"
            ".sh,.rg{display:none}"
            ".blue-line,.link-line,.cnt-step,.cnt-final,.sv0,.sv1,.sv2,.sv1 .stat-muted{animation:none!important}"
            ".cnt-step{opacity:0!important}.cnt-final{opacity:1!important}"
        )
    cls_attr = f' class="{svg_cls}"' if svg_cls else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg"{cls_attr} width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


# ---- 1 · hero -----------------------------------------------------------------
def hero(interactive=False):
    h = 420
    src = open(PORTRAIT).read()
    rows = re.findall(r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>', src, re.S)
    portrait = []
    for i, (y, txt) in enumerate(rows):
        # rows "print" top to bottom like a slow terminal
        portrait.append(
            f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
            f'xml:space="preserve" x="20" y="{y}" fill="{INK}" font-size="7.2" '
            f'textLength="800" lengthAdjust="spacing">{txt}</text>'
        )
    s = 0.41
    link_inner = (
        f'<text x="48" y="396" font-family="{MONO}" font-size="13" fill="{INK}">theaamirjamadar.vercel.app</text>'
        # Effect: Vercel link underline (hidden at rest via dashoffset 205)
        f'<line class="link-line" x1="48" y1="401" x2="251" y2="401" stroke="{TECH}" stroke-width="1.5" stroke-linecap="round"/>'
        # Effect: Diagonal arrow nudge (.nu loops gently in autoplay; .nu-wrap nudges on hover in interactive)
        f'<g class="nu-wrap"><text class="nu" x="256" y="396" font-family="{MONO}" font-size="13" fill="{TECH}">&#8599;</text></g>'
    )
    if interactive:
        link_inner = f'<a href="https://theaamirjamadar.vercel.app/" target="_blank" rel="noopener">{link_inner}</a>'
    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{TECH}"/><stop offset=".58" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(0)}>
  <rect class="live" x="48" y="49" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="66" y="57" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">2ND-YEAR CSE STUDENT AT AMBIT</text>
</g>
<text class="r" {d(0.15)} x="44" y="190" font-family="{SERIF}" font-size="116" letter-spacing="-2.5" fill="{INK}">Aamir</text>
<text class="r" {d(0.3)} x="44" y="290" font-family="{SERIF}" font-style="italic" font-size="116" letter-spacing="-2.5" fill="url(#shine)">Jamadar</text>
<g class="r" {d(0.55)}>
  {text_lines(48, 338, ["2nd-year CSE student at AMBIT.", "I like solving problems and building small projects."], 27, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')}
</g>
<g class="f" {d(0.8)}>
  {link_inner}
</g>
<g transform="translate(520 46) scale({s}) translate(-20 -37)" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
  {''.join(portrait)}
</g>
"""
    if interactive:
        # Version 1: hover-triggered underline draw + diagonal arrow nudge (idle state matches original)
        extra_css = (
            ".link-line{stroke-dasharray:205;stroke-dashoffset:205;transition:stroke-dashoffset .35s cubic-bezier(.2,.8,.2,1)}"
            ".nu-wrap{transform-box:fill-box;transition:transform .28s cubic-bezier(.2,.8,.2,1)}"
        )
    else:
        # Version 2 (Autoplay): draws link underline on load (1.0s) and replays gently every 7s; .nu loops arrow nudge
        extra_css = (
            "@keyframes link-loop{0%,6%{stroke-dashoffset:205;opacity:1}16%,78%{stroke-dashoffset:0;opacity:1}86%{stroke-dashoffset:0;opacity:0}87%,100%{stroke-dashoffset:205;opacity:0}}"
            ".link-line{stroke-dasharray:205;stroke-dashoffset:205;animation:link-loop 7s cubic-bezier(.2,.8,.2,1) 1.0s infinite}"
        )
    out = svg(
        W, h, body, ["serif", "serif-i", "sans", "mono"],
        "Aamir Jamadar. 2nd-year CSE student at AMBIT. I like solving problems and building small projects.",
        extra_css=extra_css, include_fonts=not interactive, svg_cls="v1-svg" if interactive else "",
    )
    if interactive:
        return out
    write("hero.svg", out)


# ---- 2 · activity (monthly bars) ------------------------------------------------
def activity(data, interactive=False):
    h = 340
    monthly = data["monthly"][-12:]
    best = max(monthly, key=lambda m: m["total"])
    top = max(best["total"], 1)
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        is_best = m is best and m["total"] > 0
        bh = 4 if m["total"] == 0 else max(8, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = TECH if is_best else (PAPER_DEEP if m["total"] == 0 else INK)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if m["total"] > 0:
            val_fill = TECH if is_best else MUTED
            bars.append(
                f'<text class="p" style="animation-delay:{2.4 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{val_fill}">{m["total"]:,}</text>'
            )
    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    streak_note = "current streak, and the longest" if cs >= ls else f"current streak, longest {ls}"
    total_days = len(data["days"])
    # Effect: Streak stats (idle dark/grey -> blue sequentially)
    stats = [
        (f'{cs} <tspan font-style="italic">days</tspan>', streak_note),
        (f'{data["active_days"]}<tspan class="stat-muted"> / {total_days}</tspan>', "days with a commit"),
        (f'{data["best_day"]["count"]}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text class="stat-val sv{i}" x="650" y="{y}" font-family="{SERIF}" font-size="40">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')

    total = data["total_contributions"]
    contrib_x = 38 + sum(SERIF_52_ADV.get(ch, 20.0) for ch in f"{total:,} ")

    if interactive:
        # Version 1: JS requestAnimationFrame counts #act-total 0 -> total on hover; CSS staggers stats grey -> blue
        heading = (
            f'<g class="r" {d(2.0)}>'
            f'<text id="act-total" data-target="{total}" x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{total:,}</text>'
            f'<text x="{contrib_x:.1f}" y="114" font-family="{SERIF}" font-size="52" font-style="italic" fill="{INK}">contributions</text>'
            f'</g>'
        )
        extra_css = (
            f".stat-val{{fill:{INK};transition:fill .25s ease}}"
            ".stat-muted{fill:#8e8e93;transition:fill .25s ease}"
        )
    else:
        # Version 2 (Autoplay): pure CSS 8s synchronized loop:
        #   0%..10% (0.0s..0.8s): total counts 0 -> total
        #   14%..33% (1.1s..2.6s): streak stats turn blue one by one, hold until 76%, return to idle 76%..86%
        extra_css_parts = [
            f"@keyframes st0{{0%,14%{{fill:{INK}}}19%,76%{{fill:{TECH}}}86%,100%{{fill:{INK}}}}}",
            f"@keyframes st1{{0%,21%{{fill:{INK}}}26%,76%{{fill:{TECH}}}86%,100%{{fill:{INK}}}}}",
            f"@keyframes st1m{{0%,21%{{fill:#8e8e93}}26%,76%{{fill:{TECH}}}86%,100%{{fill:#8e8e93}}}}",
            f"@keyframes st2{{0%,28%{{fill:{INK}}}33%,76%{{fill:{TECH}}}86%,100%{{fill:{INK}}}}}",
            f".stat-val{{fill:{INK}}}",
            ".stat-muted{fill:#8e8e93}",
            ".sv0{animation:st0 8s ease 2.00s infinite both}",
            ".sv1{animation:st1 8s ease 2.00s infinite both}",
            ".sv1 .stat-muted{animation:st1m 8s ease 2.00s infinite both}",
            ".sv2{animation:st2 8s ease 2.00s infinite both}",
        ]
        if total > 0:
            vals = []
            for i in range(20):
                v = round(total * (1 - (1 - i / 19) ** 1.4))
                if not vals or v > vals[-1]:
                    vals.append(v)
            if vals[-1] != total:
                vals.append(total)
            k = len(vals)
            extra_css_parts.append(".cnt-step{opacity:0}")
            extra_css_parts.append("@keyframes cnt-fin{0%{opacity:0}10%,100%{opacity:1}}")
            extra_css_parts.append(".cnt-final{opacity:0;animation:cnt-fin 8s steps(1,end) 2.00s infinite both}")
            cnt_els = []
            for i, v in enumerate(vals[:-1]):
                p0 = i / (k - 1) * 10
                p1 = (i + 1) / (k - 1) * 10
                kf = f"0%{{opacity:1}}{p1:.2f}%,100%{{opacity:0}}" if i == 0 else f"0%{{opacity:0}}{p0:.2f}%{{opacity:1}}{p1:.2f}%,100%{{opacity:0}}"
                extra_css_parts.append(f"@keyframes cnt{i}{{{kf}}}")
                extra_css_parts.append(f".c{i}{{animation:cnt{i} 8s steps(1,end) 2.00s infinite}}")
                cnt_els.append(f'<text class="cnt-step c{i}" x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{v:,}</text>')
            cnt_els.append(f'<text class="cnt-final" x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{total:,}</text>')
            cnt_els.append(f'<text x="{contrib_x:.1f}" y="114" font-family="{SERIF}" font-size="52" font-style="italic" fill="{INK}">contributions</text>')
            heading = f'<g class="r" {d(2.0)}>{"".join(cnt_els)}</g>'
        else:
            heading = f'<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">0 <tspan font-style="italic">contributions</tspan></text>'
        extra_css = "".join(extra_css_parts)

    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
{heading}
{''.join(bars)}
{''.join(side)}
"""
    out = svg(
        W, h, body, ["serif", "serif-i", "sans", "mono"],
        f'{total:,} contributions in the last year, {cs}-day streak',
        extra_css=extra_css, include_fonts=not interactive, svg_cls="v1-svg" if interactive else "",
    )
    if interactive:
        return out
    write("activity.svg", out)


# ---- 3 · blue contribution graph -----------------------------------------------
BLUE = [PAPER_DEEP, "#c8d3ff", "#8aa0ff", TECH, "#1a3be0"]


def level_for(day, max_count):
    c = day["count"]
    if c <= 0:
        return 0
    if "level" in day and 1 <= int(day["level"]) <= 4:
        return int(day["level"])
    ratio = c / max(max_count, 1)
    return 1 if ratio <= 0.25 else 2 if ratio <= 0.5 else 3 if ratio <= 0.75 else 4


def heatmap(data, interactive=False):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 108
    max_count = max((d["count"] for d in days), default=1)
    cells, month_cols = [], {}
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        ym = (date.year, date.month)
        if ym not in month_cols:
            month_cols[ym] = (col, date.strftime("%b"))
        elif row == 0 and date.day <= 7:
            month_cols[ym] = (col, date.strftime("%b"))
        c = day["count"]
        lvl = level_for(day, max_count)
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{BLUE[lvl]}">'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    months = sorted(month_cols.values(), key=lambda x: x[0])
    # Drop leading partial month if the next month label sits within 2 columns
    if len(months) >= 2 and months[1][0] - months[0][0] <= 2:
        months = months[1:]
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy - 10}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months
    )
    legend_x = right - len(BLUE) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 8}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(BLUE)
    )
    h = gy + 7 * step + 44
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="r" {d(0.8)}>
  <text x="42" y="60" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{TECH}">in blue</tspan></text>
  <!-- Effect: "in blue" left-to-right underline -->
  <line class="blue-line" x1="165" y1="65" x2="251" y2="65" stroke="{TECH}" stroke-width="2" stroke-linecap="round"/>
</g>
<text class="f" {d(0.8)} x="{right}" y="58" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">REFRESHED EVERY 3H</text>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 18}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(BLUE) * 14 + 2}" y="{gy + 7 * step + 18}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    if interactive:
        # Version 1: hover-triggered left-to-right underline draw (hidden when idle)
        extra_css = ".blue-line{stroke-dasharray:88;stroke-dashoffset:88;transition:stroke-dashoffset .38s cubic-bezier(.2,.8,.2,1)}"
    else:
        # Version 2 (Autoplay): draws left-to-right on load (1.15s) and replays gently every 7s
        extra_css = (
            "@keyframes blue-loop{0%,6%{stroke-dashoffset:88;opacity:1}16%,78%{stroke-dashoffset:0;opacity:1}86%{stroke-dashoffset:0;opacity:0}87%,100%{stroke-dashoffset:88;opacity:0}}"
            ".blue-line{stroke-dasharray:88;stroke-dashoffset:88;animation:blue-loop 7s cubic-bezier(.2,.8,.2,1) 1.15s infinite}"
        )
    out = svg(
        W, h, body, ["serif", "serif-i", "mono"],
        f'Contribution graph: {data["total_contributions"]:,} contributions in the last year',
        extra_css=extra_css, include_fonts=not interactive, svg_cls="v1-svg" if interactive else "",
    )
    if interactive:
        return out
    write("heatmap.svg", out)


# ---- 4 · footer link pills (Portfolio, LinkedIn, Email) ----------------------
LINK_PILLS = [
    ("portfolio", "Portfolio", "https://theaamirjamadar.vercel.app/"),
    ("linkedin", "LinkedIn", "https://www.linkedin.com/in/jamadaraamir/"),
    ("email", "Email", "mailto:aamirjamadar2007@gmail.com"),
]


def link_pill(slug, label, url, delay=0.0, interactive=False):
    """Small blue link pill matching brand tokens (autoplay nudge for README, full hover for interactive)."""
    tw = len(label) * 7.2
    pw, ph = round(tw + 44), 30
    body = (
        f'<g class="pill">'
        f'<rect class="pill-bg" width="{pw}" height="{ph}" rx="8" fill="{TECH}"/>'
        f'<text x="14" y="19" font-family="{MONO}" font-size="12" fill="#ffffff">{escape(label)}</text>'
        f'<line class="pill-line" x1="14" y1="23" x2="{14 + tw:.1f}" y2="23" stroke="#ffffff" stroke-width="1.2" stroke-linecap="round" '
        f'style="stroke-dasharray:{tw + 2:.1f};stroke-dashoffset:{tw + 2:.1f}"/>'
        f'<g class="nu-wrap"><text class="nu" style="animation-delay:{delay:.2f}s" x="{pw - 22}" y="19" font-family="{MONO}" font-size="12" fill="#ffffff">&#8599;</text></g>'
        f'</g>'
    )
    extra_css = (
        ".pill{transform-box:fill-box;transition:transform .24s cubic-bezier(.2,.8,.2,1),filter .24s cubic-bezier(.2,.8,.2,1);filter:drop-shadow(0 0 0 rgba(47,85,255,0))}"
        ".pill-bg{transition:fill .24s ease}"
        ".pill-line{transition:stroke-dashoffset .3s cubic-bezier(.2,.8,.2,1)}"
        ".nu-wrap{transform-box:fill-box;transition:transform .24s cubic-bezier(.2,.8,.2,1)}"
        "svg:hover .pill{transform:translateY(-2px);filter:drop-shadow(0 6px 10px rgba(47,85,255,.28))}"
        "svg:hover .pill-bg{fill:#1a3be0}"
        "svg:hover .pill-line{stroke-dashoffset:0!important}"
        "svg:hover .nu-wrap{transform:translate(3px,-3px)}"
    )
    svg_str = svg(
        pw, ph, body, ["mono"], f"{label} ↗",
        extra_css=extra_css, bottom=0, include_fonts=not interactive,
        svg_cls="v1-pill-svg" if interactive else "",
    )
    if interactive:
        rel = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        return f'<a class="pill-link" href="{escape(url)}"{rel}>{svg_str}</a>'
    write(f"link-{slug}.svg", svg_str)


def interactive_page(data):
    """Render Version 1: self-contained interactive HTML page with inline SVGs into docs/index.html."""
    fonts_css = font_face(["serif", "serif-i", "sans", "mono"])
    hero_svg = hero(interactive=True)
    heat_svg = heatmap(data, interactive=True)
    act_svg = activity(data, interactive=True)
    pills_html = "".join(link_pill(slug, lbl, url, i * 0.2, interactive=True) for i, (slug, lbl, url) in enumerate(LINK_PILLS))
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Aamir Jamadar — GitHub Profile Cards (Interactive)</title>
  <style>
    {fonts_css}
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 32px 16px;
      background: #ffffff;
      color: {INK};
      font-family: {SANS};
      -webkit-font-smoothing: antialiased;
    }}
    .stack {{
      max-width: {W}px;
      margin: 0 auto;
    }}
    .card-slot {{
      display: block;
    }}
    .v1-svg {{
      width: 100%;
      height: auto;
      display: block;
      overflow: visible;
      /* Effect 1: Card lift + soft shadow */
      transform: translateY(0);
      filter: drop-shadow(0 0 0 rgba(17, 17, 17, 0));
      transition: transform .28s cubic-bezier(.2, .8, .2, 1), filter .28s cubic-bezier(.2, .8, .2, 1);
    }}
    .card-slot:hover .v1-svg {{
      transform: translateY(-4px);
      filter: drop-shadow(0 12px 18px rgba(17, 17, 17, .12));
    }}
    /* Effect 2: "in blue" underline draws left to right */
    #heatmap:hover .blue-line {{ stroke-dashoffset: 0; }}
    /* Effect 4: Streak numbers switch from grey/dark to blue one by one */
    #activity:hover .sv0 {{ fill: {TECH}; transition-delay: 0s; }}
    #activity:hover .sv1,
    #activity:hover .sv1 .stat-muted {{ fill: {TECH}; transition-delay: .15s; }}
    #activity:hover .sv2 {{ fill: {TECH}; transition-delay: .30s; }}
    /* Effect 5: Vercel link underline + diagonal arrow nudge */
    #hero:hover .link-line {{ stroke-dashoffset: 0; }}
    #hero:hover .nu-wrap {{ transform: translate(4px, -4px); }}
    .footer-pills {{
      display: flex;
      justify-content: center;
      align-items: center;
      gap: 10px;
      margin-top: 8px;
      flex-wrap: wrap;
    }}
    .pill-link {{
      display: inline-block;
      text-decoration: none;
    }}
    .v1-pill-svg {{
      display: block;
      overflow: visible;
    }}
    @media (prefers-reduced-motion: reduce) {{
      .v1-svg, .blue-line, .link-line, .nu-wrap, .stat-val, .stat-muted, .pill, .pill-bg, .pill-line {{ transition: none !important; }}
      .card-slot:hover .v1-svg {{ transform: none; filter: none; }}
      #hero:hover .nu-wrap, .pill-link:hover .nu-wrap {{ transform: none; }}
      .pill-link:hover .pill {{ transform: none; filter: none; }}
    }}
  </style>
</head>
<body>
  <main class="stack">
    <section id="hero" class="card-slot">{hero_svg}</section>
    <section id="heatmap" class="card-slot">{heat_svg}</section>
    <section id="activity" class="card-slot">{act_svg}</section>
    <nav class="footer-pills" aria-label="Profile links">{pills_html}</nav>
  </main>
  <script>
    // Effect 3: Count total contributions from 0 up to target on every hover
    (function () {{
      const slot = document.getElementById("activity");
      const numEl = document.getElementById("act-total");
      if (!slot || !numEl) return;
      const target = Number(numEl.dataset.target || 0);
      const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      let rafId = 0;

      function format(n) {{
        return n.toLocaleString("en-US");
      }}

      slot.addEventListener("mouseenter", () => {{
        if (reduced || target <= 0) return;
        cancelAnimationFrame(rafId);
        const start = performance.now();
        const duration = 650;
        function tick(now) {{
          const t = Math.min((now - start) / duration, 1);
          const eased = 1 - Math.pow(1 - t, 2.2);
          numEl.textContent = format(Math.round(target * eased));
          if (t < 1) rafId = requestAnimationFrame(tick);
        }}
        rafId = requestAnimationFrame(tick);
      }});

      slot.addEventListener("mouseleave", () => {{
        cancelAnimationFrame(rafId);
        numEl.textContent = format(target);
      }});
    }})();
  </script>
</body>
</html>
"""
    os.makedirs(DOCS, exist_ok=True)
    path = os.path.join(DOCS, "index.html")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print(f"wrote docs/index.html ({len(page) // 1024} KB)")


if __name__ == "__main__":
    data = json.load(open(DATA))
    hero()
    activity(data)
    heatmap(data)
    for i, (slug, lbl, url) in enumerate(LINK_PILLS):
        link_pill(slug, lbl, url, i * 0.2)
    interactive_page(data)
