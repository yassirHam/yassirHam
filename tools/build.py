"""Generates the 3D SVG artwork used in the profile README.

Run from the repo root:  python tools/build.py
Everything is plain SVG + SMIL/CSS animation with fonts embedded as data URIs,
so it renders the same inside GitHub's <img> sandbox on every machine.
Needs: fonttools, brotli (font subsetting) and the gh CLI (contribution data).
"""
import base64
import html
import io
import math
import random
import textwrap
from functools import lru_cache
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ICONS = ASSETS / "icons"
FLUENT = ASSETS / "fluent"
FONT_DIR = Path(__file__).resolve().parent / "fonts"

# Sandstone Mono palette (unified 1:1 with yassirHam/my_portfolio)
BG = "#111111"           # --obsidian
NIGHT = "#0d0d0d"        # --night
SURFACE = "#141414"      # --bg (TRACE obsidian canvas)
INK = "#1b1b1b"          # --ink
CARD = "#201f1d"         # --surface
ELEVATED = "#2a2926"     # --elevated
GRAPHITE = "#42403c"     # --graphite
ASH = "#a6a298"          # --ash
SECONDARY = "#c9c5ba"    # --secondary
SAND = "#d6d2c4"         # --sand
GOLD = "#d9ac66"         # --gold
PULSE = "#e8c682"        # --pulse (champagne-gold neural pulse)
PULSE_HI = "#fceabe"     # --pulse-hi
CANVAS = "#faf7f0"       # --canvas / --text (paper ivory)

DISPLAY = "'Orb', 'Segoe UI', Arial, sans-serif"      # Orbitron: ASCII only!
FONT = "'SG', 'Segoe UI', Arial, sans-serif"          # Space Grotesk
MONO = "'JB', Consolas, monospace"                    # JetBrains Mono

random.seed(7)
esc = lambda s: html.escape(s, quote=True)   # safe for both text nodes and attributes


def f(v):
    """Compact number formatting."""
    return f"{v:.1f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------- fonts
FONT_FACES = {  # css family -> [(source file, weight)]
    "Orb": [("Orbitron", 900)],
    "SG": [("SpaceGrotesk", 400), ("SpaceGrotesk", 700)],
    "JB": [("JetBrainsMono", 500)],
}
CHARSET = "".join(chr(c) for c in range(32, 127)) + "·→ōŌ–—’×é"
REDUCED_MOTION = "@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}"


@lru_cache(None)
def woff2(src, weight):
    """Pin the variable font to one weight, subset it, return base64 woff2."""
    font = instancer.instantiateVariableFont(TTFont(FONT_DIR / f"{src}.ttf"), {"wght": weight})
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    sub = subset.Subsetter(opts)
    sub.populate(text=CHARSET)
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def write(name, svg):
    faces = []
    for fam, variants in FONT_FACES.items():
        if f"'{fam}'" in svg:
            for src, w in variants:
                faces.append(f"@font-face{{font-family:'{fam}';font-weight:{w};"
                             f"src:url(data:font/woff2;base64,{woff2(src, w)}) format('woff2')}}")
    cut = svg.index(">") + 1
    svg = svg[:cut] + f"<style>{''.join(faces)}{REDUCED_MOTION}</style>" + svg[cut:]
    (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{name}: {len(svg.encode()) / 1024:.0f} KB")


def fluent(key):
    """Microsoft Fluent 3D emoji (MIT), embedded so GitHub's image proxy can't break them."""
    return "data:image/png;base64," + base64.b64encode((FLUENT / f"{key}.png").read_bytes()).decode()


def icon_uri(key):
    return "data:image/svg+xml;base64," + base64.b64encode((ICONS / f"{key}.svg").read_bytes()).decode()


def wrap(text, px, size):
    """Wrap by an estimated Space Grotesk character width."""
    return textwrap.wrap(text, max(10, int(px / (size * 0.53))))


def extruded_text(text, x, y, size, depth=8, anchor="start", face=CANVAS, side="#36342f", edge="#1f1e1b", spacing=2):
    """Architectural 3D extrusion: stacked warm-graphite depth layers with crisp ivory face."""
    common = (f'x="{x}" font-family="{DISPLAY}" font-size="{size}" font-weight="900" '
              f'letter-spacing="{spacing}" text-anchor="{anchor}"')
    layers = [f'<text {common} y="{y}" dx="{i}" dy="{i}" fill="{side if i > 1 else edge}">{esc(text)}</text>'
              for i in range(depth, 0, -1)]
    layers.append(f'<text {common} y="{y}" fill="{face}" stroke="{PULSE_HI}" stroke-opacity=".22" stroke-width=".8">{esc(text)}</text>')
    return "\n".join(layers)


COMMON_DEFS = f"""
<filter id="glow" x="-40%" y="-40%" width="180%" height="180%">
  <feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
<filter id="bigGlow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="24"/></filter>
<radialGradient id="panelBg" cx=".5" cy=".35" r=".85">
  <stop offset="0" stop-color="{INK}"/><stop offset=".65" stop-color="{SURFACE}"/><stop offset="1" stop-color="{BG}"/>
</radialGradient>"""


def panel(W, H):
    return (f'<rect width="{W}" height="{H}" rx="14" fill="url(#panelBg)"/>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{SAND}" stroke-opacity=".22" stroke-width="1"/>')


# ---------------------------------------------------------------- 3D mesh
def icosphere(subdiv=1):
    t = (1 + 5 ** 0.5) / 2
    verts = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
             (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
             (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
             (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    norm = lambda v: tuple(c / math.sqrt(sum(k * k for k in v)) for c in v)
    verts = [norm(v) for v in verts]
    for _ in range(subdiv):
        cache, new_faces = {}, []

        def mid(a, b):
            key = tuple(sorted((a, b)))
            if key not in cache:
                va, vb = verts[a], verts[b]
                verts.append(norm(tuple((va[i] + vb[i]) / 2 for i in range(3))))
                cache[key] = len(verts) - 1
            return cache[key]

        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            new_faces += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = new_faces
    edges = sorted({tuple(sorted(e)) for a, b, c in faces for e in ((a, b), (b, c), (c, a))})
    return verts, edges


def project(v, angle, tilt, cx, cy, r, cam=3.2):
    x, y, z = v
    ca, sa = math.cos(angle), math.sin(angle)
    x, z = x * ca + z * sa, -x * sa + z * ca           # spin around Y
    ct, st = math.cos(tilt), math.sin(tilt)
    y, z = y * ct - z * st, y * st + z * ct            # tilt around X
    k = cam / (cam - z)                                # perspective divide
    return cx + x * r * k, cy - y * r * k, z


def spinning_globe(cx, cy, r, frames=48, dur=18):
    verts, edges = icosphere(1)
    tilt = math.radians(-18)
    per_frame = [[project(v, 2 * math.pi * i / frames, tilt, cx, cy, r) for v in verts] for i in range(frames + 1)]
    ds = ["".join(f"M{f(p[a][0])} {f(p[a][1])}L{f(p[b][0])} {f(p[b][1])}" for a, b in edges) for p in per_frame]
    out = [f'<path fill="none" stroke="url(#gGlobe)" stroke-width="1" stroke-opacity=".72" d="{ds[0]}">'
           f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(ds)}"/></path>']
    # vertices: depth-modulated Sandstone nodes with Champagne-Gold neural pulse hubs
    for vi in range(len(verts)):
        anim = lambda attr, vals: f'<animate attributeName="{attr}" dur="{dur}s" repeatCount="indefinite" values="{";".join(vals)}"/>'
        is_hub = vi % 7 == 0
        out.append(f'<circle fill="{PULSE_HI if is_hub else SAND}"{" filter=\"url(#glow)\"" if is_hub else ""}>'
                   + anim("cx", [f(p[vi][0]) for p in per_frame])
                   + anim("cy", [f(p[vi][1]) for p in per_frame])
                   + anim("r", [f((1.5 if is_hub else 1.1) + 1.4 * (p[vi][2] + 1)) for p in per_frame])
                   + anim("opacity", [f"{0.18 + 0.82 * (p[vi][2] + 1) / 2:.2f}" for p in per_frame])
                   + "</circle>")
    return "\n".join(out)


def stars(w, n, max_y):
    out = []
    for _ in range(n):
        x, y = random.uniform(0, w), random.uniform(0, max_y)
        d = random.uniform(2.5, 6.5)
        out.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{random.choice([0.5, 0.7, 0.9, 1.1])}" fill="{CANVAS}">'
                   f'<animate attributeName="opacity" values=".08;.65;.08" dur="{f(d)}s" begin="{f(random.uniform(0, d))}s" repeatCount="indefinite"/></circle>')
    return "\n".join(out)


def synth_floor(w, horizon, bottom, vx, lines=14, rays=26):
    """Perspective grid that scrolls toward the viewer."""
    out = [f'<g stroke="{SAND}" stroke-opacity=".34" stroke-width="1" mask="url(#floorFade)">']
    for i in range(rays + 1):
        out.append(f'<line x1="{vx}" y1="{horizon}" x2="{f(-w * 0.6 + i / rays * w * 2.2)}" y2="{bottom}"/>')
    pos = lambda k: horizon + (bottom - horizon) * (k / lines) ** 2.2
    for k in range(lines):
        y0, y1 = f(pos(k)), f(pos(k + 1))
        out.append(f'<line x1="0" x2="{w}" y1="{y0}" y2="{y0}">'
                   f'<animate attributeName="y1" values="{y0};{y1}" dur="1.8s" repeatCount="indefinite"/>'
                   f'<animate attributeName="y2" values="{y0};{y1}" dur="1.8s" repeatCount="indefinite"/></line>')
    out.append("</g>")
    return "\n".join(out)


def floor_defs(W, H, horizon):
    return f"""<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".35" stop-color="#fff" stop-opacity=".48"/><stop offset="1" stop-color="#fff" stop-opacity=".85"/>
</linearGradient>
<mask id="floorFade"><rect y="{horizon}" width="{W}" height="{H - horizon}" fill="url(#fade)"/></mask>
<clipPath id="frame"><rect width="{W}" height="{H}" rx="14"/></clipPath>"""


# ---------------------------------------------------------------- hero
def hero():
    W, H, horizon = 1000, 420, 300
    gx, gy = 770, 175
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Yassir Hamri, Data and AI engineering student">
<defs>{COMMON_DEFS}
<radialGradient id="sky" cx=".74" cy=".42" r=".78">
  <stop offset="0" stop-color="{CARD}"/><stop offset=".55" stop-color="{SURFACE}"/><stop offset="1" stop-color="{BG}"/>
</radialGradient>
<linearGradient id="gGlobe" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="{PULSE}"/><stop offset=".55" stop-color="{SAND}"/><stop offset="1" stop-color="{GRAPHITE}"/>
</linearGradient>
{floor_defs(W, H, horizon)}
</defs>
<g clip-path="url(#frame)">
<rect width="{W}" height="{H}" fill="url(#sky)"/>
{stars(W, 84, horizon - 12)}
<circle cx="{gx}" cy="{gy}" r="126" fill="{PULSE}" opacity=".14" filter="url(#bigGlow)"/>
<rect y="{horizon}" width="{W}" height="{H - horizon}" fill="{NIGHT}"/>
{synth_floor(W, horizon, H, gx)}
<line x1="0" x2="{W}" y1="{horizon}" y2="{horizon}" stroke="{PULSE}" stroke-opacity=".7" stroke-width="1.5"/>
<g transform="translate({gx} {gy}) rotate(-14)">
  <ellipse rx="185" ry="44" fill="none" stroke="{SAND}" stroke-opacity=".42" stroke-width="1.25" stroke-dasharray="5 9">
    <animate attributeName="stroke-dashoffset" values="0;-140" dur="8s" repeatCount="indefinite"/>
  </ellipse>
  <circle r="4.8" fill="{PULSE}" filter="url(#glow)">
    <animateMotion dur="8s" repeatCount="indefinite" path="M185 0A185 44 0 1 1 -185 0A185 44 0 1 1 185 0"/>
  </circle>
</g>
{spinning_globe(gx, gy, 118)}
<ellipse cx="{gx}" cy="346" rx="105" ry="12" fill="#000000" opacity=".5" filter="url(#bigGlow)"/>
<text x="60" y="88" font-family="{MONO}" font-size="15" fill="{PULSE}" letter-spacing="1">&gt; kudake, kyōka_suigetsu.py</text>
{extruded_text("YASSIR", 56, 165, 70, depth=9, face=CANVAS, spacing=3)}
{extruded_text("HAMRI", 56, 245, 70, depth=9, face=PULSE, side="#4a3e28", edge="#262015", spacing=3)}
<text x="60" y="283" font-family="{FONT}" font-size="17" fill="{SAND}" font-weight="700" letter-spacing=".4">Data &amp; AI Engineering · LLMs · RAG · MLOps · IoT</text>
<text x="60" y="396" font-family="{MONO}" font-size="13" fill="{SECONDARY}">ENSA Al Hoceima · class of 2027 · Morocco<tspan fill="{PULSE}">
  <animate attributeName="opacity" values="1;0;1" dur="1.1s" repeatCount="indefinite"/> █</tspan></text>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{SAND}" stroke-opacity=".28" stroke-width="1"/>
</svg>"""
    write("hero.svg", svg)


# ---------------------------------------------------------------- section headers
def header(name, text, icon):
    W, H = 1000, 88
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(text)}">
<defs>{COMMON_DEFS}
<linearGradient id="bar" x1="0" x2="1">
  <stop offset="0" stop-color="{PULSE}"/><stop offset=".38" stop-color="{SAND}" stop-opacity=".55"/><stop offset="1" stop-color="{SAND}" stop-opacity="0"/>
</linearGradient>
</defs>
<image href="{fluent(icon)}" x="2" y="12" width="54" height="54"/>
{extruded_text(text, 70, 54, 34, depth=5, face=CANVAS, spacing=3)}
<circle cx="74" cy="72" r="3" fill="{PULSE}"/>
<rect x="84" y="71" width="880" height="1.5" rx=".75" fill="url(#bar)"/>
</svg>"""
    write(name, svg)


# ---------------------------------------------------------------- about panel
ABOUT_PARAS = [
    "I'm Yassir, 22, from Morocco. I'm doing my engineering degree in AI at ENSA Al Hoceima and graduating in 2027. "
    "Everything is going according to plan.",
    "Most of my time goes into making LLMs actually useful: fine-tuning them, plugging them into real documents, "
    "and teaching them to say \"I don't know\" instead of casting Kyōka Suigetsu on you. "
    "When I get tired of GPUs, I go bother an ESP32.",
]
ABOUT_FACTS = [
    ("brain", "My RAG pipelines cite their sources. Unlike Aizen, they won't spend 100 years lying to you."),
    ("whale", "I've lost more nights to Docker networking than I'd like to admit. That part was not in the plan."),
    ("bug", "You say your bug is impossible to fix? Don't use such strong words. It makes you look weak."),
    ("tongue", "Arabic, French and English are at Bankai level. Chinese and German are still in Shikai."),
    ("tea", "Powered by Moroccan mint tea. Yes, way too much sugar."),
]


def about():
    W, X = 1000, 56
    parts = [extruded_text("YOKOSO, I'M YASSIR", X - 2, 82, 30, depth=4, face=CANVAS, spacing=2.5),
             f'<text x="{X}" y="112" font-family="{MONO}" font-size="14" fill="{PULSE}">// yōkoso, watashi no GitHub e · welcome to my GitHub</text>']
    y = 158
    for para in ABOUT_PARAS:
        for line in wrap(para, W - 2 * X, 17):
            parts.append(f'<text x="{X}" y="{y}" font-family="{FONT}" font-size="17" fill="{CANVAS}">{esc(line)}</text>')
            y += 28
        y += 12
    parts.append(f'<line x1="{X}" x2="{W - X}" y1="{y - 6}" y2="{y - 6}" stroke="{SAND}" stroke-opacity=".2" stroke-width="1"/>')
    y += 24
    for i, (icon, text) in enumerate(ABOUT_FACTS):
        parts.append(f'<g class="row" style="animation-delay:{i * .12:.2f}s">'
                     f'<image href="{fluent(icon)}" x="{X}" y="{y - 22}" width="32" height="32"/>'
                     f'<text x="{X + 48}" y="{y}" font-family="{FONT}" font-size="16" fill="{SECONDARY}">{esc(text)}</text></g>')
        y += 46
    H = y + 8
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(' '.join(ABOUT_PARAS))}">
<defs>{COMMON_DEFS}</defs>
<style>
  .row {{ animation: slide .65s cubic-bezier(.23,1,.32,1) both; }}
  @keyframes slide {{ from {{ opacity: 0; transform: translateX(-10px) }} to {{ opacity: 1; transform: none }} }}
</style>
{panel(W, H)}
{"".join(parts)}
</svg>"""
    write("about.svg", svg)


# ---------------------------------------------------------------- isometric tech stack
STACK = [
    ("LANGUAGES", [("py", "Python"), ("java", "Java"), ("c", "C"), ("cpp", "C++"), ("js", "JavaScript"), ("ts", "TypeScript")]),
    ("AI + DATA", [("pytorch", "PyTorch"), ("sklearn", "scikit-learn"), ("postgres", "PostgreSQL"), ("mysql", "MySQL"), ("selenium", "Selenium")]),
    ("BACKEND", [("fastapi", "FastAPI"), ("spring", "Spring Boot"), ("rabbitmq", "RabbitMQ"), ("git", "Git"), ("linux", "Linux")]),
    ("CLOUD + OPS", [("docker", "Docker"), ("kubernetes", "Kubernetes"), ("terraform", "Terraform"), ("githubactions", "Actions"), ("aws", "AWS"), ("azure", "Azure")]),
]
# Monochromatic Sandstone Mono architectural elevation ramp
ROW_COLORS = [
    (PULSE, "#6e5b38"),      # Champagne-Gold
    (SAND, "#5c5952"),       # Sandstone
    (GOLD, "#66502f"),       # Classic Gold
    (SECONDARY, "#4c4a44"),  # Warm Stone
]


def cube(cx, ty, a, key, label, top, side, delay):
    """Isometric cube; ty = y of the top rhombus' left/right corners."""
    w, h = a * math.sqrt(3), a / 2
    L, R = cx - w / 2, cx + w / 2
    top_face = f"{f(cx)},{f(ty - h)} {f(R)},{f(ty)} {f(cx)},{f(ty + h)} {f(L)},{f(ty)}"
    left = f"{f(L)},{f(ty)} {f(cx)},{f(ty + h)} {f(cx)},{f(ty + h + a)} {f(L)},{f(ty + a)}"
    right = f"{f(cx)},{f(ty + h)} {f(R)},{f(ty)} {f(R)},{f(ty + a)} {f(cx)},{f(ty + h + a)}"
    ic = a * 0.84
    off = (a - ic) / 2
    m = f"matrix(0.866 0.5 0 1 {f(L)} {f(ty)})"   # icon square -> left face
    d = f"animation-delay:{delay:.2f}s"
    return f"""<g>
  <ellipse cx="{f(cx)}" cy="{f(ty + a + h + 14)}" rx="{f(w * .42)}" ry="6" fill="#000000" opacity=".42" class="shadow" style="{d}"/>
  <g class="lift" style="{d}">
    <polygon points="{left}" fill="{CARD}" stroke="{SAND}" stroke-opacity=".35" stroke-width=".9"/>
    <image href="{icon_uri(key)}" width="{f(ic)}" height="{f(ic)}" x="{f(off)}" y="{f(off)}" transform="{m}"/>
    <polygon points="{right}" fill="{side}" stroke="{SAND}" stroke-opacity=".35" stroke-width=".9"/>
    <polygon points="{top_face}" fill="{top}" fill-opacity=".92" stroke="{CANVAS}" stroke-opacity=".35" stroke-width=".9"/>
    <polygon points="{top_face}" fill="url(#shine)"/>
  </g>
  <text x="{f(cx)}" y="{f(ty + a + h + 38)}" text-anchor="middle" font-family="{FONT}" font-size="13" font-weight="700" fill="{CANVAS}">{label}</text>
</g>"""


def stack():
    W, a, row_h, step = 1000, 44, 150, 126
    last_cx = W - 40 - a * math.sqrt(3) / 2              # right margin = left margin (40)
    first_cx = last_cx - step * (max(len(r[1]) for r in STACK) - 1)
    H = 46 + row_h * len(STACK)
    parts = []
    for r, (title, items) in enumerate(STACK):
        top, side = ROW_COLORS[r]
        base = 74 + r * row_h
        mid = base + a / 2 + 4                           # vertical middle of the cube body
        if r > 0:
            ry = base - 58
            parts.append(f'<line x1="40" x2="{W - 40}" y1="{f(ry)}" y2="{f(ry)}" stroke="{SAND}" stroke-opacity=".1" stroke-width="1"/>')
        parts.append(f'<text x="40" y="{f(mid)}" font-family="{DISPLAY}" font-size="13" font-weight="900" letter-spacing="2" fill="{top}">{title}</text>')
        parts.append(f'<rect x="40" y="{f(mid + 12)}" width="32" height="2" rx="1" fill="{top}" fill-opacity=".8"/>')
        for i, (key, label) in enumerate(items):
            parts.append(cube(first_cx + i * step, base, a, key, label, top, side, delay=r * 0.3 + i * 0.16))
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Tech stack: {', '.join(l for _, items in STACK for _, l in items)}">
<defs>{COMMON_DEFS}
<linearGradient id="shine" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CANVAS}" stop-opacity=".42"/><stop offset=".5" stop-color="{CANVAS}" stop-opacity="0"/></linearGradient>
</defs>
<style>
  .lift {{ animation: float 3.8s cubic-bezier(.37,0,.63,1) infinite; }}
  .shadow {{ animation: shrink 3.8s cubic-bezier(.37,0,.63,1) infinite; transform-box: fill-box; transform-origin: center; }}
  @keyframes float {{ 0%,100% {{ transform: translateY(0) }} 50% {{ transform: translateY(-6px) }} }}
  @keyframes shrink {{ 0%,100% {{ transform: scale(1); opacity:.42 }} 50% {{ transform: scale(.78); opacity:.18 }} }}
</style>
{panel(W, H)}
{"".join(parts)}
</svg>"""
    write("stack.svg", svg)


# ---------------------------------------------------------------- project cards
PROJECTS = [
    ("dhakira", "books", "Dhakira", "built at UM6P · summer 2026",
     "Ask it anything about your company docs. It answers with sources. No sources, no answer, no illusions.",
     ["FastAPI", "Spring Boot", "pgvector", "RabbitMQ"], PULSE),
    ("medical", "stethoscope", "Medical Bot", "Qwen2.5-7B · 4-bit QLoRA",
     "I fine-tuned a 7B model on 125k medical chats. My GPU still hasn't forgiven me.",
     ["PyTorch", "QLoRA", "FAISS", "Docker"], SAND),
    ("jobs", "briefcase", "Job Intelligent", "scrape → clean → match",
     "I scraped job boards so I'd never have to scroll them again. Now it matches people to offers too.",
     ["Selenium", "PostgreSQL", "Power BI"], GOLD),
    ("iot", "antenna", "IoT Sensor", "ESP32 → MQTT → Azure",
     "A tiny ESP32 that snitches to Azure every time something moves. Live demo inside.",
     ["C++", "ESP32", "MQTT", "Azure"], PULSE_HI),
    ("pfe", "gradcap", "gestion-PFE", "Java EE scheduler",
     "Final-year project scheduling at my school was pure chaos. Now an app runs it. All according to plan.",
     ["Java EE", "MySQL", "LangChain4j"], SECONDARY),
    ("spam", "fishing", "Phish Catcher", "Random Forest + SVM",
     "Catches 97% of spam and phishing emails. The other 3% are probably from my bank.",
     ["scikit-learn", "FastAPI", "Docker"], PULSE),
]


def card(key, icon, title, sub, blurb, tags, color):
    W, H = 480, 250
    cw, ch, d, tilt = 420, 180, 13, 13      # face size, extrusion depth, slant of the top edge
    x0, y0 = 22, 20
    face = f"M{x0} {y0 + tilt}L{x0 + cw} {y0}L{x0 + cw} {y0 + ch}L{x0} {y0 + ch + tilt}Z"
    side = f"M{x0 + cw} {y0}L{x0 + cw + d} {y0 + d}L{x0 + cw + d} {y0 + ch + d}L{x0 + cw} {y0 + ch}Z"
    bottom = f"M{x0} {y0 + ch + tilt}L{x0 + cw} {y0 + ch}L{x0 + cw + d} {y0 + ch + d}L{x0 + d} {y0 + ch + tilt + d}Z"
    skew = f"matrix(1 {-tilt / cw:.4f} 0 1 {x0} {y0 + tilt})"   # content follows the slanted face
    pad = 26
    lines = wrap(blurb, cw - 2 * pad, 14)
    assert len(lines) <= 3, (title, lines)
    ty = 92 + (len(lines) - 1) * 20 + 16       # tags sit right under the last text line
    tag_svg, tx = [], pad
    for t in tags:
        tw = 18 + len(t) * 7.3
        tag_svg.append(f'<rect x="{f(tx)}" y="{ty}" width="{f(tw)}" height="24" rx="12" fill="{ELEVATED}" stroke="{color}" stroke-opacity=".55" stroke-width="1"/>'
                       f'<text x="{f(tx + tw / 2)}" y="{ty + 16}" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{color}">{esc(t)}</text>')
        tx += tw + 8
    body = "".join(f'<tspan x="{pad}" y="{92 + i * 20}">{esc(l)}</tspan>' for i, l in enumerate(lines))
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(title)}: {esc(blurb)}">
<defs>
<linearGradient id="face" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{CARD}"/><stop offset="1" stop-color="{SURFACE}"/></linearGradient>
<linearGradient id="sweep" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="{CANVAS}" stop-opacity="0"/><stop offset=".5" stop-color="{CANVAS}" stop-opacity=".07"/><stop offset="1" stop-color="{CANVAS}" stop-opacity="0"/>
</linearGradient>
<clipPath id="clipFace"><path d="{face}"/></clipPath>
<filter id="soft" x="-20%" y="-20%" width="140%" height="160%"><feGaussianBlur stdDeviation="8"/></filter>
</defs>
<style>
  .card {{ animation: bob 4.6s cubic-bezier(.37,0,.63,1) infinite; }}
  @keyframes bob {{ 0%,100% {{ transform: translateY(0) }} 50% {{ transform: translateY(-3.5px) }} }}
</style>
<ellipse cx="{x0 + (cw + d) / 2 + 4}" cy="{H - 13}" rx="196" ry="9" fill="#000000" opacity=".52" filter="url(#soft)"/>
<g class="card">
  <path d="{bottom}" fill="{GRAPHITE}" fill-opacity=".65"/>
  <path d="{side}" fill="{color}" fill-opacity=".32"/>
  <path d="{face}" fill="url(#face)" stroke="{color}" stroke-opacity=".65" stroke-width="1.25"/>
  <g clip-path="url(#clipFace)">
    <rect x="-200" y="0" width="140" height="{H}" fill="url(#sweep)" transform="skewX(-20)">
      <animate attributeName="x" values="-200;720" dur="5.8s" repeatCount="indefinite"/>
    </rect>
  </g>
  <g transform="{skew}">
    <image href="{fluent(icon)}" x="{pad - 2}" y="16" width="44" height="44"/>
    <text x="{pad + 54}" y="38" font-family="{DISPLAY}" font-size="19" font-weight="900" letter-spacing="1" fill="{CANVAS}">{esc(title)}</text>
    <text x="{pad + 54}" y="57" font-family="{MONO}" font-size="12" fill="{color}">{esc(sub)}</text>
    <text font-family="{FONT}" font-size="14" fill="{SECONDARY}">{body}</text>
    {"".join(tag_svg)}
  </g>
</g>
</svg>"""
    write(f"card-{key}.svg", svg)


# ---------------------------------------------------------------- master plan (currently cooking)
PLAN = [
    ("satellite", "ORION", "phase 1 · research", PULSE,
     "My research playground. Vision models, time series and knowledge graphs glued together with LangGraph "
     "agents, so they can reason about factory sensors and images at the same time."),
    ("robot", "SENTINEL", "phase 2 · MLOps", SAND,
     "MLOps on AWS/EKS that deploys models, watches them for drift and rolls back on its own. "
     "Infrastructure that doesn't need me awake. That's the plan."),
]
RECEIPTS = ["Global UGRAD semi-finalist (2023–24)", "Oracle OCI AI Foundations certified",
            "IBM courses: Istio & Kubernetes (×2)", "n8n + Canva pipeline: 90% less manual work"]


def plan():
    W, gap, m = 1000, 24, 30
    cw = (W - 2 * m - gap) / 2
    parts, card_h = [], 204
    for i, (icon, name, phase, color, text) in enumerate(PLAN):
        x = m + i * (cw + gap)
        parts.append(f'<rect x="{f(x)}" y="{m}" width="{f(cw)}" height="{card_h}" rx="12" fill="{INK}" stroke="{SAND}" stroke-opacity=".22" stroke-width="1"/>')
        parts.append(f'<line x1="{f(x + 20)}" x2="{f(x + cw - 20)}" y1="{m + 0.5}" y2="{m + 0.5}" stroke="{color}" stroke-opacity=".75" stroke-width="1.5"/>')
        parts.append(f'<circle cx="{f(x + cw - 24)}" cy="{m + 24}" r="3.5" fill="{color}"/>')
        parts.append(f'<image href="{fluent(icon)}" x="{f(x + 24)}" y="{m + 22}" width="44" height="44"/>')
        parts.append(f'<text x="{f(x + 82)}" y="{m + 46}" font-family="{DISPLAY}" font-size="22" font-weight="900" letter-spacing="1.5" fill="{CANVAS}">{name}</text>')
        parts.append(f'<text x="{f(x + 82)}" y="{m + 66}" font-family="{MONO}" font-size="12" fill="{color}">{esc(phase)}</text>')
        for j, line in enumerate(wrap(text, cw - 48, 15)[:4]):
            parts.append(f'<text x="{f(x + 24)}" y="{m + 106 + j * 23}" font-family="{FONT}" font-size="15" fill="{SECONDARY}">{esc(line)}</text>')
    ry = m + card_h + gap
    rh = 124
    parts.append(f'<rect x="{m}" y="{ry}" width="{W - 2 * m}" height="{rh}" rx="12" fill="{INK}" stroke="{SAND}" stroke-opacity=".24" stroke-width="1"/>')
    parts.append(f'<image href="{fluent("trophy")}" x="{m + 22}" y="{ry + 18}" width="40" height="40"/>')
    parts.append(f'<text x="{m + 76}" y="{ry + 45}" font-family="{DISPLAY}" font-size="17" font-weight="900" letter-spacing="2" fill="{PULSE}">PROOF I DON\'T JUST TALK</text>')
    colw = (W - 2 * m - 48) / 2
    for k, item in enumerate(RECEIPTS):
        cx = m + 24 + (k % 2) * colw
        cy = ry + 84 + (k // 2) * 26
        parts.append(f'<circle cx="{f(cx + 4)}" cy="{cy - 5}" r="3.2" fill="{PULSE}"/>'
                     f'<text x="{f(cx + 18)}" y="{cy}" font-family="{FONT}" font-size="15" fill="{CANVAS}">{esc(item)}</text>')
    H = ry + rh + m
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Current projects: ORION and Sentinel. {esc('. '.join(RECEIPTS))}">
<defs>{COMMON_DEFS}</defs>
{panel(W, H)}
{"".join(parts)}
</svg>"""
    write("plan.svg", svg)


# ---------------------------------------------------------------- footer
def footer():
    W, H, horizon = 1000, 210, 100
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="All according to plan. Thanks for scrolling">
<defs>{COMMON_DEFS}
{floor_defs(W, H, horizon)}
</defs>
<g clip-path="url(#frame)">
<rect width="{W}" height="{H}" fill="{SURFACE}"/>
{stars(W, 38, horizon - 5)}
<rect y="{horizon}" width="{W}" height="{H - horizon}" fill="{NIGHT}"/>
{synth_floor(W, horizon, H, 500, lines=10)}
<line x1="0" x2="{W}" y1="{horizon}" y2="{horizon}" stroke="{PULSE}" stroke-opacity=".7" stroke-width="1.5"/>
{extruded_text("ALL ACCORDING TO PLAN", 500, 54, 32, depth=5, anchor="middle", face=CANVAS, spacing=3.5)}
<text x="500" y="84" text-anchor="middle" font-family="{MONO}" font-size="13" fill="{SECONDARY}">thanks for scrolling. you were under Kyōka Suigetsu the whole time.</text>
</g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="none" stroke="{SAND}" stroke-opacity=".24" stroke-width="1"/>
</svg>"""
    write("footer.svg", svg)


# ---------------------------------------------------------------- 3D contribution city
CONTRIB_QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{contributionCount weekday}}}}}}"""


def fetch_contrib(login="yassirHam"):
    """Pull the last year of contributions through the gh CLI (no token handling here)."""
    import json
    import subprocess
    out = subprocess.run(["gh", "api", "graphql", "-f", f"query={CONTRIB_QUERY}", "-f", f"login={login}"],
                         capture_output=True, text=True, check=True).stdout
    cal = json.loads(out)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], [[(d["weekday"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]]


def contrib_city():
    total, weeks = fetch_contrib()
    peak = max((c for w in weeks for _, c in w), default=1) or 1
    W, H = 1000, 590
    a = 14
    cx30, s30 = a * 0.866, a * 0.5
    span = (len(weeks) + 7) * cx30                 # isometric footprint width
    ox, oy = (W - span) / 2, 150                   # centred horizontally
    palette = ["#242320", GRAPHITE, "#8f8a80", SAND, PULSE]
    level = lambda c: 0 if c == 0 else min(4, 1 + int(4 * c / (peak + 1)))
    cells = sorted(((wi, d, c) for wi, w in enumerate(weeks) for d, c in w), key=lambda t: (t[0] + t[1], t[0]))
    bars = []
    for wi, d, c in cells:
        x = ox + (wi - d) * cx30 + 7 * cx30        # weeks run down-right, weekdays down-left
        y = oy + (wi + d) * s30
        h = 2 if c == 0 else 6 + 70 * (c / peak) ** .8
        col = palette[level(c)]
        top = f"{f(x)},{f(y - h)} {f(x + cx30)},{f(y - h + s30)} {f(x)},{f(y - h + 2 * s30)} {f(x - cx30)},{f(y - h + s30)}"
        left = f"{f(x - cx30)},{f(y - h + s30)} {f(x)},{f(y - h + 2 * s30)} {f(x)},{f(y + 2 * s30)} {f(x - cx30)},{f(y + s30)}"
        right = f"{f(x)},{f(y - h + 2 * s30)} {f(x + cx30)},{f(y - h + s30)} {f(x + cx30)},{f(y + s30)} {f(x)},{f(y + 2 * s30)}"
        bars.append(f'<g class="b" style="animation-delay:{(wi + d) * 0.02:.2f}s">'
                    f'<polygon points="{left}" fill="{col}" fill-opacity=".58"/>'
                    f'<polygon points="{right}" fill="{col}" fill-opacity=".84"/>'
                    f'<polygon points="{top}" fill="{col}" stroke="{CANVAS}" stroke-opacity="{.32 if c else .07}" stroke-width=".5"/></g>')
    active = sum(1 for w in weeks for _, c in w if c)
    best = max((c for w in weeks for _, c in w), default=0)
    stat = lambda x, anchor, y, val, label, col: (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{DISPLAY}" font-size="30" font-weight="900" fill="{col}">{val}</text>'
        f'<text x="{x}" y="{y + 22}" text-anchor="{anchor}" font-family="{FONT}" font-size="12" font-weight="700" letter-spacing="2" fill="{ASH}">{label}</text>')
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="3D contribution graph: {total} contributions in the last year">
<defs>{COMMON_DEFS}</defs>
<style>
  .b {{ transform-box: fill-box; transform-origin: 50% 100%; animation: rise 1.1s cubic-bezier(.16,1,.3,1) both; }}
  @keyframes rise {{ from {{ transform: scaleY(0); opacity: 0 }} to {{ transform: scaleY(1); opacity: 1 }} }}
</style>
{panel(W, H)}
{stars(W, 36, 110)}
{"".join(bars)}
{stat(40, "start", 58, total, "CONTRIBUTIONS · LAST 12 MONTHS", PULSE)}
{stat(W / 2, "middle", 58, active, "ACTIVE DAYS", CANVAS)}
{stat(W - 40, "end", 58, best, "BEST DAY", SAND)}
</svg>"""
    write("contrib-city.svg", svg)


if __name__ == "__main__":
    hero()
    about()
    header("h-about.svg", "WHO AM I", "technologist")
    header("h-stack.svg", "MY STACK", "toolbox")
    header("h-projects.svg", "STUFF I SHIPPED", "hammer")
    header("h-cooking.svg", "THE MASTER PLAN", "cooking")
    header("h-contrib.svg", "COMMIT CITY", "city")
    stack()
    for p in PROJECTS:
        card(*p)
    plan()
    footer()
    contrib_city()
