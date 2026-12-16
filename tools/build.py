"""Build the profile illustrations with python tools/build.py.

Install tools/requirements.txt first. The globe uses public-domain Natural Earth
land polygons. Refresh the optional activity snapshot with --activity and an
authenticated GitHub CLI. All artwork runs offline in GitHub's image sandbox.
"""

import argparse
import base64
import hashlib
import html
import io
import json
import math
import random
import subprocess
import textwrap
import urllib.request
from datetime import date
from functools import lru_cache
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT_DIR = ROOT / "tools" / "fonts"
IVORY = "#faf7f0"
SAND = "#d6d2c4"
GOLD = "#e8c682"
MONO = "'JB', Consolas, monospace"
FONT = "'SG', Arial, sans-serif"


def esc(value):
    return html.escape(str(value), quote=True)


def f(v):
    """Compact number formatting."""
    return f"{v:.1f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------- fonts
FONT_FACES = {  # css family -> [(source file, weight)]
    "SG": [("SpaceGrotesk", 400), ("SpaceGrotesk", 700)],
    "JB": [("JetBrainsMono", 500)],
}
CHARSET = "".join(chr(c) for c in range(32, 127)) + "·→ōŌ–—’×é°“”"


@lru_cache(None)
def woff2(src, weight):
    """Pin the variable font to one weight, subset it, return base64 woff2."""
    font = instancer.instantiateVariableFont(
        TTFont(FONT_DIR / f"{src}.ttf"), {"wght": weight}
    )
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    sub = subset.Subsetter(opts)
    sub.populate(text=CHARSET)
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = "woff2"
    font.recalcTimestamp = False
    font.save(buf)
    return base64.b64encode(buf.getvalue()).decode()


def write(name, svg):
    faces = []
    for fam, variants in FONT_FACES.items():
        if f"'{fam}'" in svg:
            for src, w in variants:
                faces.append(
                    f"@font-face{{font-family:'{fam}';font-weight:{w};font-display:swap;"
                    f"src:url(data:font/woff2;base64,{woff2(src, w)}) format('woff2')}}"
                )
    if faces:
        cut = svg.index(">") + 1
        svg = svg[:cut] + f"<style>{''.join(faces)}</style>" + svg[cut:]
    (ASSETS / name).write_text(svg, encoding="utf-8")
    print(f"{name}: {len(svg.encode()) / 1024:.0f} KB")


DEFS = """
<linearGradient id="metal" x2="1" y2=".8">
 <stop stop-color="#fff8df"/><stop offset=".34" stop-color="#e8c682"/>
 <stop offset=".7" stop-color="#bd8744"/><stop offset="1" stop-color="#fceabe"/>
</linearGradient>
<linearGradient id="glass" x2=".85" y2="1">
 <stop stop-color="#5d5850"/><stop offset=".3" stop-color="#302e2b"/>
 <stop offset=".68" stop-color="#1c1b19"/><stop offset="1" stop-color="#494339"/>
</linearGradient>
<linearGradient id="edge">
 <stop stop-color="#3a3026"/><stop offset=".48" stop-color="#997442"/>
 <stop offset=".5" stop-color="#ffe7b5"/><stop offset=".52" stop-color="#59422b"/>
 <stop offset=".9" stop-color="#2a2621"/><stop offset="1" stop-color="#c69c63"/>
</linearGradient>
<radialGradient id="halo">
 <stop stop-color="#efbc6d" stop-opacity=".55"/>
 <stop offset="1" stop-color="#d9ac66" stop-opacity="0"/>
</radialGradient>
<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">
 <circle cx="9" cy="9" r=".85" fill="#d6d2c4" opacity=".17"/>
</pattern>
<style>
@media (prefers-reduced-motion:no-preference) {
 .drift {animation:drift 5s ease-in-out infinite alternate}
 .pulse {animation:pulse 2.8s ease-in-out infinite alternate}
 .trace {animation:trace 26s linear infinite}
 
}
@keyframes drift {to {transform:translateY(-5px)}}
@keyframes pulse {to {opacity:.28}}
@keyframes trace {to {stroke-dashoffset:-360}}

</style>
"""


def label(
    x,
    y,
    value,
    size=16,
    color=IVORY,
    *,
    mono=False,
    bold=False,
    tracking=0,
    anchor="start",
):
    family = MONO if mono else FONT
    weight = 500 if mono else (700 if bold else 400)
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-family="{family}" font-weight="{weight}" '
        f'font-size="{size}" letter-spacing="{tracking}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def panel(name, title, width, height, art, defs=""):
    write(
        name + ".svg",
        f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
<title>{esc(title)}</title>
<defs>{DEFS}{defs}
<clipPath id="frame"><rect width="{width}" height="{height}" rx="16"/></clipPath></defs>
<g clip-path="url(#frame)">
<rect width="{width}" height="{height}" fill="#141414"/>
{art}
<rect x=".5" y=".5" width="{width-1}" height="{height-1}" fill="none" stroke="#d6d2c4" stroke-opacity=".24" rx="16"/>
</g></svg>""",
    )


def spark(x, y, r=3):
    return f"""<g transform="translate({f(x)} {f(y)})">
<circle r="{r*6}" fill="url(#halo)" class="pulse"/>
<circle r="{r}" fill="#ffefd0"/></g>"""


def stars(width, height, seed=10):
    rng = random.Random(seed)
    return "".join(
        f'<circle cx="{rng.randrange(width)}" cy="{rng.randrange(height)}" r="{f(rng.uniform(.4,1.4))}" fill="#fceabe" opacity="{f(rng.uniform(.1,.65))}"/>'
        for _ in range(width * height // 1550)
    )


def ribbons(width, baseline, amplitude):
    lines = []
    for i in range(23):
        t = i / 22
        wave = f"M0 {f(baseline-amplitude*t)} C{width*.27} {f(baseline+amplitude*1.5*t)} {width*.66} {f(baseline-amplitude*2.5*t)} {width} {f(baseline-20+amplitude*t)}"
        lines.append(
            f'<path d="{wave}" stroke="#d9ac66" stroke-width=".7" opacity="{f(.15+t*.32)}"/>'
        )
    return '<g fill="none">' + "".join(lines) + "</g>"


# Orthographic projection looking toward the Mediterranean.
def project(lon, lat):
    delta = math.radians(lon - 15)
    phi = math.radians(lat)
    tilt = math.radians(22)
    x = math.cos(phi) * math.sin(delta)
    y = math.cos(phi) * math.cos(delta)
    z = math.sin(phi)
    return (
        x * 161,
        (y * math.sin(tilt) - z * math.cos(tilt)) * 161,
        y * math.cos(tilt) + z * math.sin(tilt),
    )


def land_dots():
    url = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/693f11422f4e08d2da4566b854dda53eb7c39fb3/geojson/ne_110m_land.geojson"
    with urllib.request.urlopen(url, timeout=25) as response:
        raw = response.read()
    if (
        hashlib.sha256(raw).hexdigest()
        != "9e0729ee253ca7d7a5c4ae9395fb1902264c5377c52e224d13dd85010e2835d9"
    ):
        raise ValueError("Check the updated Natural Earth map before rebuilding")
    # Intersect latitude scanlines with the coastline. Thin the dots near the poles.
    edges = []
    for feature in json.loads(raw)["features"]:
        for ring in feature["geometry"]["coordinates"]:
            edges.extend(zip(ring, ring[1:]))
    dots = [[] for _ in range(5)]
    rng = random.Random(12)
    for j in range(-76, 77):
        lat = j * 1.15
        cuts = sorted(
            x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            for (x1, y1), (x2, y2) in edges
            if (y1 <= lat < y2 or y2 <= lat < y1)
        )
        step = 1.15 / math.cos(math.radians(lat))
        for west, east in zip(cuts[::2], cuts[1::2]):
            lon = math.ceil(west / step) * step
            while lon < east:
                x, y, depth = project(lon, lat)
                if depth > 0:
                    level = max(
                        0, min(4, int(2.6 - x / 125 - y / 98 + rng.uniform(-1, 1)))
                    )
                    dots[level].append(f"M{f(x)} {f(y)}h.01")
                lon += step
    colors = ["#815e38", "#af834c", "#d9ac66", "#ebc686", "#fff1c9"]
    return "".join(
        f'<path stroke="{color}" stroke-linecap="round" stroke-width="{1.5+i*.21}" d="{"".join(group)}"/>'
        for i, (color, group) in enumerate(zip(colors, dots))
    )


def globe():
    grid = []
    for k in range(-75, 91, 15):
        for meridian in (True, False):
            coords = []
            for j in range(-90, 91, 2):
                x, y, z = project(k + 15, j) if meridian else project(j + 15, k)
                if z >= 0:
                    coords.append(f"{f(x)},{f(y)}")
            if coords:
                grid.append(f'<polyline points="{" ".join(coords)}"/>')
    x, y, _ = project(-3.93, 35.25)
    # Split the satellite track so that its far side disappears behind Earth.
    orbit = """<g transform="rotate(-23)">
    <ellipse rx="245" ry="57" fill="none" stroke="#fceabe" stroke-opacity=".75"/>
    <ellipse rx="258" ry="65" fill="none" stroke="#ca9550" stroke-dasharray="2 5" opacity=".65"/>
    <ellipse rx="245" ry="57" pathLength="360" fill="none" stroke="#fff3ce" stroke-width="7" stroke-linecap="round" stroke-dasharray=".1 179.9" class="trace"/>
    <ellipse rx="245" ry="57" pathLength="360" fill="none" stroke="#ffd388" stroke-width="15" stroke-opacity=".23" stroke-linecap="round" stroke-dasharray=".1 179.9" class="trace"/>
    </g>"""
    return f"""<g transform="translate(749 207)">
<circle r="264" fill="url(#halo)" opacity=".65"/>
<circle r="182" fill="none" stroke="#e8c682" stroke-dasharray="1 7" stroke-width="4" opacity=".48"/>
<circle r="173" fill="none" stroke="#d9ac66" opacity=".35"/>
{orbit}
<circle r="162" fill="url(#ocean)" stroke="url(#metal)" stroke-width="1.6"/>
<g stroke="#e8c682" stroke-opacity=".23" fill="none" stroke-width=".7">{"".join(grid)}</g>
{land_dots()}
<circle r="161" fill="url(#shade)"/>
<g clip-path="url(#front)">{orbit}</g>
<g transform="translate({f(x)} {f(y)})">
<circle r="12" stroke="#ffdf9b" stroke-width="2" fill="#141414" opacity=".82"/>
<circle r="19" stroke="#fff4cc" fill="none" class="pulse"/>
{spark(0,0,5)}
<path d="M-9 -9l-60 -60h-99" fill="none" stroke="#fff0c5"/>
{label(-166,-78,"AL HOCEIMA",13,IVORY,mono=True,tracking=1)}
</g>
{spark(-116,-113,4)}
</g>"""


def hero():
    defs = """
<radialGradient id="ocean" cx=".2" cy=".13" r=".9">
 <stop stop-color="#675036"/><stop offset=".48" stop-color="#28231d"/><stop offset="1" stop-color="#0d0d0d"/>
</radialGradient>
<radialGradient id="shade" cx=".28" cy=".26" r=".78">
 <stop offset=".32" stop-color="#111" stop-opacity="0"/><stop offset=".88" stop-color="#0d0d0d" stop-opacity=".78"/>
 <stop offset="1" stop-color="#d9ac66" stop-opacity=".2"/>
</radialGradient>
<clipPath id="front"><path d="M-300 127L300 -127V300H-300Z"/></clipPath>"""
    art = f"""{stars(1000,420)}
<g opacity=".65">{ribbons(1000,389,54)}</g>
{globe()}
<path d="M48 51h18m-9 -9v18M50 44l14 14m-14 0 14 -14" stroke="#e8c682" stroke-width="2"/>
{label(80,56,"kudake, kyōka_suigetsu.py",16,GOLD,mono=True)}
{label(42,168,"Yassir",124,IVORY,bold=True,tracking=-7)}
{label(42,275,"Hamri.",124,GOLD,bold=True,tracking=-7)}
{label(50,321,"Forward Deployed AI Engineer (to be)",25,IVORY,bold=True,tracking=-.7)}
{label(51,351,"LLMs · RAG · MLOps · IoT",17,SAND,mono=True)}
"""
    panel(
        "hero",
        "Yassir Hamri · Forward Deployed AI Engineer (to be) · Al Hoceima, Morocco",
        1000,
        420,
        art,
        defs,
    )


def plate(width, depth=12, lit=False):
    scale = width / 200
    surface = "metal" if lit else "glass"
    return f"""<g transform="scale({scale})" stroke-linejoin="round">
<path d="M-100 0L0 47 100 0v{depth}L0 {47+depth} -100 {depth}Z" fill="url(#edge)" stroke="#d9ac66" stroke-width=".7"/>
<path d="M-100 0L0 47 100 0 0 -47Z" fill="url(#{surface})" stroke="#fceabe" stroke-width="1.3"/>
<path d="M-87 0L0 41 87 0 0 -41Z" fill="none" stroke="#fff4dc" stroke-opacity=".38"/>
<path d="M-98 5L0 51 98 5" fill="none" stroke="#ffe6b3" opacity=".45"/>
</g>"""


# The first two layers represent projects in the profile: ORION, Medical Bot and Dhakira.
STACK = [
    (
        "MACHINE LEARNING + VISION",
        "network",
        [
            ("pytorch", "PyTorch"),
            ("sklearn", "scikit-learn"),
            ("qlora", "QLoRA"),
            ("clip", "CLIP"),
            ("vlm", "VLMs"),
            ("peft", "PEFT"),
        ],
    ),
    (
        "LLMs + RETRIEVAL",
        "search",
        [
            ("rag", "RAG"),
            ("langgraph", "LangGraph"),
            ("faiss", "FAISS"),
            ("vector", "pgvector"),
            ("embed", "Embeddings"),
            ("hybrid", "Hybrid search"),
        ],
    ),
    (
        "LANGUAGES",
        "code",
        [
            ("py", "Python"),
            ("java", "Java"),
            ("c", "C"),
            ("cpp", "C++"),
            ("js", "JavaScript"),
            ("ts", "TypeScript"),
        ],
    ),
    (
        "BACKEND + TOOLS",
        "server",
        [
            ("fastapi", "FastAPI"),
            ("spring", "Spring Boot"),
            ("rabbitmq", "RabbitMQ"),
            ("git", "Git"),
            ("linux", "Linux"),
            ("selenium", "Selenium"),
        ],
    ),
    (
        "DATABASES + PIPELINES",
        "database",
        [
            ("postgres", "PostgreSQL"),
            ("mysql", "MySQL"),
            ("redis", "Redis"),
            ("spark", "Spark"),
            ("kafka", "Kafka"),
            ("n8n", "n8n"),
        ],
    ),
    (
        "CLOUD + OPS",
        "cloud",
        [
            ("docker", "Docker"),
            ("kubernetes", "Kubernetes"),
            ("terraform", "Terraform"),
            ("githubactions", "Actions"),
            ("aws", "AWS"),
            ("azure", "Azure"),
        ],
    ),
]

# Line icons for concepts without a bundled logo.
GLYPHS = {
    "network": "M-11 -7L0 -12 11 -7V7L0 12 -11 7Z M-11 -7L0 0 11 -7M0 0V12M0 -12V0L11 7M0 0L-11 7",
    "search": "M6 6l6 6M9 -2a11 11 0 1 1 -22 0a11 11 0 1 1 22 0M-7 -4h10M-7 0h7",
    "code": "M-5 -6l-7 6 7 6M5 -6l7 6 -7 6M2 -9l-4 18",
    "server": "M-11 -3h22v-8h-22zM-11 3h22v8h-22zM-8 -7h3m-3 14h3",
    "database": "M-11 -6a11 5 0 1 0 22 0a11 5 0 1 0 -22 0v12a11 5 0 0 0 22 0v-12M-11 0a11 5 0 0 0 22 0",
    "cloud": "M-7 7a6 6 0 0 1 -1 -12a8 8 0 0 1 15 0a6 6 0 0 1 0 12Z",
    "qlora": "M-10 11v-22M0 11v-22M10 11v-22M-13 4h6M-3 -6h6M7 1h6",
    "clip": "M-12 -4v-7h7M12 -4v-7h-7M-12 4v7h7M12 4v7h-7M-8 4l5 -6 4 4 3 -3 4 5M4 -6h.5",
    "vlm": "M-12 -11h24v17H3l-6 6v-6h-9ZM-8 1l5 -6 5 6M5 -6h3M5 -2h3",
    "peft": "M-12 0h7l5 -9 5 18 3 -9h4M-12 -10h4M8 10h4",
    "rag": "M-11 -11H3l5 5v5M-11 -11v22h9M-7 -5h8M-7 0h4M7 7l5 5M8 3a5 5 0 1 1 -10 0a5 5 0 1 1 10 0",
    "langgraph": "M-8 -9h16v5M8 2v7H-8V4M-12 -11l4 2 -4 3M-3 0h6M-5 0a3 3 0 1 1 -6 0a3 3 0 1 1 6 0M11 0a3 3 0 1 1 -6 0a3 3 0 1 1 6 0",
    "faiss": "M-12 3h1M-8 -9h1M1 -4h1M-4 9h1M12 -10h1M7 8h1M-1 1a6 6 0 1 0 12 0a6 6 0 1 0 -12 0M9 5l4 5",
    "vector": "M-11 -10v21h22M-6 6L10 -10M1 -10h9v9M-6 0v6h6",
    "embed": "M-12 -4v8M-8 -9v18M-4 -6v12M0 -11v22M4 -3v6M8 -8v16M12 -5v10",
    "hybrid": "M-11 -9C0 -9 -6 0 3 0H12M-11 9C0 9 -6 0 3 0M7 -5l5 5 -5 5",
    "redis": "M-12 -6L0 -12 12 -6 0 0ZM-12 0L0 6 12 0M-12 6L0 12 12 6",
    "spark": "M0 -13l3 9 10 1 -8 6 3 9 -8 -6 -8 6 3 -9 -8 -6 10 -1Z",
    "kafka": "M-4 0v-9M-4 0v9M-4 0l11 -6M-4 0l11 6M-8 0a4 4 0 1 0 8 0a4 4 0 1 0 -8 0M-5 -11h2M-5 11h2M8 6h2M8 -6h2",
    "n8n": "M-12 2h6l5 -10h7M-6 2l5 7h8M6 -8l5 8 -4 9M-12 0v4M-1 -10v4M7 7v4",
}

STACK_STYLE = """
<style>
@media (prefers-reduced-motion:no-preference) {
 .level {animation:float 5s ease-in-out infinite}
 .stream {animation:flow 3s linear infinite}
 .sweep {animation:flow 8s linear infinite}
 .glint {animation:light 5s ease-in-out infinite}
 .gyro {animation:spin 12s linear infinite}
}
@keyframes float {0%,100%{transform:translateY(5px)}50%{transform:translateY(-5px)}}
@keyframes flow {to{stroke-dashoffset:-100}}
@keyframes light {0%,25%,100%{opacity:.08}12%{opacity:.9}}
@keyframes spin {to{transform:rotate(360deg)}}
</style>
<radialGradient id="sphere" cx=".28" cy=".18" r=".84">
 <stop stop-color="#fceabe"/><stop offset=".4" stop-color="#b27a32"/>
 <stop offset=".86" stop-color="#33271d"/><stop offset="1" stop-color="#d9ac66"/>
</radialGradient>"""


def glyph(key, color=GOLD):
    return f'<path d="{GLYPHS[key]}" fill="none" stroke="{color}" stroke-width="2.1" stroke-linejoin="round" stroke-linecap="round"/>'


def skill_icon(key):
    if key in GLYPHS:
        return f'<rect x="-18" y="-18" width="36" height="36" rx="10" fill="#2e2922" stroke="#826945"/>{glyph(key)}'
    icon = base64.b64encode((ASSETS / "icons" / (key + ".svg")).read_bytes()).decode()
    return f'<image href="data:image/svg+xml;base64,{icon}" x="-18" y="-18" width="36" height="36"/>'


def signal(path, delay):
    return f"""<g fill="none" stroke="#e8c682">
<path d="{path}" opacity=".38"/>
<path d="{path}" pathLength="100" stroke-width="2.5" stroke-dasharray="7 93" class="stream" style="animation-delay:{delay}s"/>
</g>"""


def layer(index, key):
    if key == "network":
        orbit = (
            """<ellipse rx="46" ry="17" fill="none" stroke="#392315" stroke-width="2" opacity=".5"/>
<g transform="translate(0 -29)">
<circle r="46" fill="url(#halo)"/>
<circle r="23" fill="url(#sphere)" stroke="#fff0cd"/>
<g opacity=".85">"""
            + glyph(key, IVORY)
            + """</g>
<g transform="rotate(-21) scale(1 .35)">
<circle r="45" stroke="#fff4cc" fill="none" stroke-width="2"/>
<g class="gyro"><circle r="45" fill="none" stroke="white" stroke-width="7" stroke-dasharray="9 132"/></g>
</g></g>"""
        )
    else:
        orbit = f'<g transform="matrix(3 1.4 -3 1.4 0 0)">{glyph(key)}</g>'
    return f"""<g class="level" style="animation-delay:{-index*.63}s">
<ellipse rx="143" ry="65" fill="url(#halo)" opacity=".45"/>
{plate(214,14,index==0)}
<path d="M-107 0L0 -50 107 0 0 50Z" pathLength="100" stroke="#fff2c3" stroke-width="2.5" stroke-dasharray="9 41" fill="none" class="sweep"/>
<path d="M-75 22l14 6.6m7 3.4 5 2.4" stroke="#fff6db" stroke-width="3" class="pulse"/>
{orbit}</g>"""


def stack():
    height = 128 * len(STACK) + 44
    for mobile in (False, True):
        width = 476 if mobile else 960
        center = 75 if mobile else 144
        scale = 0.55 if mobile else 1
        left = 156 if mobile else 310
        art = [f'<rect width="{left-8}" height="{height}" fill="url(#dots)"/>']
        for offset in (-55, 0, 55):
            x = center + offset * scale
            art.append(signal(f"M{x} {height-95}V80", offset / 55))
        for i, (title, key, skills) in enumerate(STACK):
            y = 84 + i * 128
            art.append(
                f'<g transform="translate({center} {y}) scale({scale})">{layer(i,key)}</g>'
            )
            if i:
                art.append(
                    f'<path d="M{left} {y-63}H{width-22}" opacity=".2" stroke="#d6d2c4"/>'
                )
            art.append(
                label(
                    left,
                    y - 32,
                    title,
                    16 if mobile else 17,
                    GOLD,
                    mono=True,
                    tracking=1.3,
                )
            )
            if mobile:
                names = [name for _, name in skills]
                for row in range(2):
                    art.append(
                        label(
                            left,
                            y + row * 27,
                            " · ".join(names[3 * row : 3 * row + 3]),
                            16,
                            IVORY,
                        )
                    )
                art.append(signal(f"M{left} {y+45}h286", -i * 0.55))
            else:
                art.append(signal(f"M251 {y}h15l26 -22H930", -i * 0.55))
                for j, (icon, name) in enumerate(skills):
                    x = left + 49 + j * 106
                    art.append(f"""<g transform="translate({x} {y+4})">
<circle r="38" class="glint" style="animation-delay:{f(-i*.55+j*.34-2)}s" fill="url(#halo)" opacity=".15"/>
{skill_icon(icon)}</g>""")
                    art.append(
                        label(x, y + 46, name, 15, IVORY, bold=True, anchor="middle")
                    )
        panel(
            "stack-mobile" if mobile else "stack",
            "My stack",
            width,
            height,
            "\n".join(art),
            STACK_STYLE,
        )


PROJECTS = [
    (
        "eye",
        "The Third Eye",
        "NASA Space Apps · 2026",
        "Is that wildfire trend real, or just a satellite switch? We checked the fire record from both sensors.",
        ["MODIS", "VIIRS", "Wildfire trends"],
    ),
    (
        "dhakira",
        "Dhakira",
        "built at UM6P · summer 2026",
        "Ask it anything about your company docs. It answers with sources. No sources, no answer, no illusions.",
        ["FastAPI", "Spring Boot", "pgvector", "RabbitMQ"],
    ),
    (
        "medical",
        "Medical Bot",
        "Qwen2.5-7B · 4-bit QLoRA",
        "I fine-tuned a 7B model on 125k medical chats. My GPU still hasn't forgiven me.",
        ["PyTorch", "QLoRA", "FAISS", "Docker"],
    ),
    (
        "crm",
        "7didan",
        "AI CRM · lead qualification",
        "I wired Odoo to FastAPI, automated lead qualification with n8n and built the Power BI data model.",
        ["Odoo", "FastAPI", "n8n", "Power BI"],
    ),
    (
        "jobs",
        "Job Intelligent",
        "scrape → clean → match",
        "I scraped job boards so I'd never have to scroll them again. Now it matches people to offers too.",
        ["Selenium", "PostgreSQL", "Power BI"],
    ),
    (
        "iot",
        "IoT Sensor",
        "ESP32 → MQTT → Azure",
        "A tiny ESP32 that snitches to Azure every time something moves. Live demo inside.",
        ["C++", "ESP32", "MQTT", "Azure"],
    ),
    (
        "pfe",
        "gestion-PFE",
        "Java EE scheduler",
        "Final-year project scheduling at my school was pure chaos. Now an app runs it. All according to plan.",
        ["Java EE", "MySQL", "LangChain4j"],
    ),
    (
        "spam",
        "Phish Catcher",
        "Random Forest + SVM",
        "Catches 97% of spam and phishing emails. The other 3% are probably from my bank.",
        ["scikit-learn", "FastAPI", "Docker"],
    ),
]


def sculpture(key):
    # Each figure shares a small isometric plinth and a different floating model.
    base = f'<g transform="translate(0 32)">{plate(114)}</g>'
    if key == "eye":
        model = """<g transform="translate(0 -10) skewY(-10)">
        <path d="M-55 0Q0 -65 55 0Q0 65 -55 0Z" fill="url(#glass)" stroke="url(#metal)" stroke-width="3"/>
        <circle r="25" fill="url(#metal)"/><circle r="17" fill="#221f19"/>
        <circle r="12" stroke="#e8c682" stroke-dasharray="2 4" fill="#111"/>
        <circle r="6" fill="url(#metal)"/><circle cx="8" cy="-9" r="4" fill="#faf7f0"/></g>"""
    elif key == "crm":
        model = '<path d="M-32 7L0 -34 32 7 0 22Z M0 -34V22" stroke="#fceabe" stroke-width="2.5" fill="none"/>'
        for x, y in [(-32, 7), (32, 7), (0, 22), (0, -34)]:
            model += f'<g transform="translate({x} {y})">{plate(28,80,y==-34)}</g>'
    elif key == "dhakira":
        model = "".join(
            f"""<g transform="translate(0 {y})">{plate(86,12,y==-19)}
        <path d="M-19 -3l23 11m-15 -15 23 11m-15 -15 23 11" stroke="#27231d" stroke-width="2"/></g>"""
            for y in (15, -2, -19)
        )
    elif key == "medical":
        cross = "M-11 -36H11V-14H32V7H11V29H-11V7H-32V-14H-11Z"
        model = (
            '<g transform="skewY(-17)">'
            + "".join(
                f'<path d="{cross}" fill="#815b2a" transform="translate({-i} {-i})"/>'
                for i in range(9, 0, -1)
            )
            + f"""
        <path d="{cross}" fill="url(#metal)" stroke="#fff2d6"/>
        <path d="M-27 -3H-10L-4 -13 2 6 9 -3H27" stroke="#211e1a" stroke-width="2.8" fill="none"/></g>"""
        )
    elif key == "jobs":
        model = ""
        for i in range(3):
            h = 21 + 17 * i
            model += f'<g transform="translate({i*24-24} {22-i*5-h})">{plate(23,h*200/23,i==2)}</g>'
        model += '<path d="M-42 -14l23 -24 10 3 13 -12m-10 0h10v10" fill="none" stroke="#fceabe" stroke-width="2.5"/>'
    elif key == "iot":
        arcs = "".join(
            f'<path d="M-{r} 0a{r*1.35} {r*1.35} 0 0 1 {2*r} 0" transform="translate(0 {-r*.76})"/>'
            for r in (16, 28, 40)
        )
        model = f"""<g stroke="url(#metal)" stroke-width="5" stroke-linecap="round" fill="none">{arcs}</g>
        <ellipse cy="21" rx="23" ry="10" fill="url(#edge)" stroke="#fceabe"/>
        <path d="M0 20V-7" stroke="#fceabe" stroke-width="4"/>{spark(0,-7,6)}"""
    elif key == "pfe":
        model = f"""<path d="M-31 -10v27q31 21 62 0v-27" fill="url(#edge)" stroke="#e8c682"/>
        <g transform="translate(0 -16)">{plate(105,9,True)}</g>
        <path d="M0 -16l37 17v21" fill="none" stroke="#fceabe" stroke-width="2"/>{spark(37,22)}"""
    else:
        model = """<g transform="skewY(-12)">
        <path d="M-36 -33L0 -47 36 -33V-8Q36 16 0 35Q-36 16 -36 -8Z" fill="url(#metal)" stroke="#ffeac6"/>
        <path d="M-27 -27L0 -38 27 -27V-8Q27 11 0 26Q-27 11 -27 -8Z" fill="url(#glass)" stroke="#41372a"/>
        <path d="M-14 -6l10 11 19 -23" stroke="#fceabe" fill="none" stroke-width="5" stroke-linecap="round"/></g>"""
    return base + f'<g class="drift">{model}</g>'


CARD_STYLE = """
<linearGradient id="paper" x2=".9" y2=".35">
 <stop stop-color="#201e1b"/><stop offset=".52" stop-color="#171615"/>
 <stop offset="1" stop-color="#453622"/>
</linearGradient>
<linearGradient id="veil" x2="0" y2="1">
 <stop stop-color="#121212" stop-opacity=".17"/>
 <stop offset=".38" stop-color="#121212" stop-opacity=".23"/>
 <stop offset=".56" stop-color="#141414" stop-opacity=".76"/>
 <stop offset="1" stop-color="#141414" stop-opacity=".98"/>
</linearGradient>
<linearGradient id="shadeText">
 <stop stop-color="#181716" stop-opacity=".88"/>
 <stop offset=".4" stop-color="#181716" stop-opacity=".79"/>
 <stop offset=".75" stop-color="#181716" stop-opacity=".05"/>
</linearGradient>
"""


def backdrop(key):
    # The drawings extend beneath the copy, fading toward its left edge.
    shapes = []
    if key == "eye":
        for i in range(22):
            coords = []
            for t in range(121):
                a = math.tau * t / 120
                r = (28 + i * 9) * (
                    1 + 0.13 * math.sin(4 * a + i * 0.12) + 0.15 * math.cos(3 * a)
                )
                coords.append(f"{f(297+r*math.cos(a))},{f(72+.71*r*math.sin(a))}")
            shapes.append(f'<polygon points="{" ".join(coords)}"/>')
    elif key == "dhakira":
        for i in range(10):
            y = 4 + 12 * i
            shapes.append(
                f'<path d="M-10 {y}Q80 {y-28} 192 {y+18} Q285 {y-19} 440 {y+7}"/>'
            )
        shapes.append('<path d="M192 22v108"/>')
    elif key == "medical":
        shapes.append(
            '<path d="M0 106H135l9 -9 9 9h15l11 -23 13 43 13 -99 13 88 9 -27 10 18h12l10 -12 8 12H430" stroke-width="2.5"/>'
        )
        for i in range(14):
            shapes.append(
                f'<path d="M0 {i*15}H420M{i*30} 0v160m15 0V0" opacity=".23"/>'
            )
    elif key == "iot":
        shapes = [
            f'<ellipse cx="344" cy="63" rx="{i*15}" ry="{i*11}"/>' for i in range(1, 23)
        ]
        shapes.append('<path d="M340 62L108 0M340 62L89 168M340 62L304 170"/>')
    elif key == "jobs":
        for i in range(32):
            y = 98 + 19 * math.sin(i * 0.5) - i * 2.2
            shapes.append(
                f'<path d="M{i*14} 162V{f(y)}h7V162" fill="#d9ac66" fill-opacity=".2"/>'
            )
        shapes.append(
            '<path d="M0 98L92 71 143 93 211 33 252 57 335 17 405 32 433 -8" stroke-width="2"/>'
        )
    elif key == "crm":
        for i in range(5):
            for j in range(4):
                x, y = 78 * i + 13 * j, 35 * j + 12
                shapes.append(
                    f'<path d="M{x} {y}h78l13 35Z"/><circle cx="{x}" cy="{y}" r="3" fill="#ffe9b3"/>'
                )
    elif key == "pfe":
        for row in range(6):
            for col in range(11):
                tint = ".35" if (row + 3 * col) % 7 == 0 else ".04"
                shapes.append(
                    f'<rect x="{40*col}" y="{26*row}" width="35" height="21" rx="3" fill="#d9ac66" fill-opacity="{tint}"/>'
                )
        shapes = ['<g transform="skewY(-8)">' + "".join(shapes) + "</g>"]
    elif key == "spam":
        for i in range(12):
            shapes.append(
                f'<path d="M0 {i*13}H{140+i*8}l58 -58H432"/><circle cx="{198+i*8}" cy="{i*13-58}" r="3" fill="#e8c682"/>'
            )
    return f"""<rect width="420" height="100%" fill="url(#paper)"/>
<g fill="none" stroke="#e8c682" stroke-width=".9" opacity=".59">{"".join(shapes)}</g>
<rect width="420" height="100%" fill="url(#shadeText)"/>
<rect width="420" height="100%" fill="url(#veil)"/>"""


def card(key, title, sub, blurb, tags):
    lines = textwrap.wrap(blurb, 44, break_on_hyphens=False)
    body = "".join(
        label(21, 148 + 23 * i, line, 17, IVORY) for i, line in enumerate(lines)
    )
    chips = []
    x = 20
    for tag in tags:
        width = 7.5 * len(tag) + 16
        chips.append(
            f'<rect x="{x}" y="220" width="{width}" height="25" rx="6" fill="#2b261f" stroke="#5c4c35"/>'
        )
        chips.append(label(x + 8, 237, tag, 12.5, GOLD, mono=True))
        x += width + 5
    art = f"""{backdrop(key)}
<circle cx="344" cy="64" r="100" fill="url(#halo)" opacity=".62"/>
<g transform="translate(343 60) scale(.90)">{sculpture(key)}</g>
{label(20,56,title,30,IVORY,bold=True,tracking=-1)}
{label(21,85,sub,14,GOLD,mono=True)}
<path d="M21 114h213l10 10h176" stroke="#d9ac66" fill="none" opacity=".48"/>
<path d="M21 114h37" stroke="#fceabe" stroke-width="2.5"/>
{body}
{"".join(chips)}
<circle cx="389" cy="232" r="14" fill="url(#metal)"/>
<path d="M384 237l10 -10m-9 0h9v9" stroke="#181511" fill="none" stroke-width="2"/>
"""
    panel("card-" + key, title + " · " + sub, 420, 262, art, CARD_STYLE)


def links():
    for key, title in [
        ("portfolio", "Portfolio"),
        ("cv", "CV (PDF)"),
        ("linkedin", "LinkedIn"),
    ]:
        bg, ink = (GOLD, "#141414") if key == "portfolio" else ("#201f1d", IVORY)
        art = f"""<svg xmlns="http://www.w3.org/2000/svg" width="144" height="42" viewBox="0 0 144 42">
<title>{title}</title>
<rect x=".5" y=".5" width="143" height="41" rx="10" stroke="#a48d67" fill="{bg}"/>
{label(19,27,title,16,ink,bold=True)}
<path d="M111 27l12 -12m-11 0h11v11" fill="none" stroke="{ink}" stroke-width="2"/>
</svg>"""
        write(f"link-{key}.svg", art)


def about():
    # The same paragraph reflows next to the board or below it on a phone.
    intro = (
        "Most of my time goes into making LLMs actually useful, fine-tuning them, "
        "plugging them into real documents, and teaching them to say “I don't know” "
        "instead of casting Kyōka Suigetsu on you. When I get tired of GPUs, I go bother an ESP32."
    )
    pins = "".join(
        f'<path d="M{i} 51v16 M{i} -51v-16 M51 {i}h16 M-51 {i}h-16"/>'
        for i in range(-42, 43, 12)
    )
    traces = []
    for side in range(4):
        for i in range(-3, 4):
            y = i * 12
            trace = f"M67 {y}h{27-abs(i)*5}l{abs(i)*16} {i*16}h85"
            traces.append(f'<g transform="rotate({side*90})">{signal(trace,i*.38)}</g>')
    board = f"""<circle r="141" fill="url(#halo)" opacity=".6"/>
<g transform="matrix(.97 .49 -.97 .49 0 0)">
{"".join(traces)}
<g stroke="url(#metal)" stroke-width="6">{pins}</g>
</g>
<g transform="translate(0 -14)">{plate(198,16)}</g>
<g transform="translate(0 -24)">{plate(152,14,True)}</g>
<g transform="translate(0 -25) skewY(-12)">{label(0,6,"ESP32",21,"#201a12",mono=True,anchor="middle")}</g>"""
    for mobile in (False, True):
        width = 420 if mobile else 950
        lines = textwrap.wrap(intro, 43 if mobile else 53, break_on_hyphens=False)
        first = 153 if mobile else 48
        line_height = 24 if mobile else 29
        height = first + (len(lines) - 1) * line_height + 33
        words = "".join(
            label(
                24 if mobile else 36,
                first + i * line_height,
                line,
                17 if mobile else 20,
                IVORY,
            )
            for i, line in enumerate(lines)
        )
        position = (
            "translate(210 84) scale(.65)" if mobile else f"translate(794 {height/2+9})"
        )
        art = f"""<rect width="{width}" height="{height}" fill="url(#dots)"/>
<g transform="{position}">{board}</g>
<rect width="{width}" height="{height}" fill="url(#{'veil' if mobile else 'shadeText'})"/>
<path d="M2 {first-14}v{height-first-6}" stroke="#e8c682" stroke-width="5"/>
{words}"""
        panel(
            "about-mobile" if mobile else "about",
            intro,
            width,
            height,
            art,
            CARD_STYLE + STACK_STYLE,
        )


def plan():
    layers = [
        [(x, y + dy) for dy in range(-10 * (n - 1), 10 * n, 20)]
        for x, y, n in [(-53, -10, 3), (-17, -22, 5), (19, -13, 4), (55, -28, 2)]
    ]
    edges = "".join(
        f"M{x} {y}L{u} {v}"
        for left, right in zip(layers, layers[1:])
        for x, y in left
        for u, v in right
    )
    nodes = "".join(spark(x, y, 3) for layer in layers for x, y in layer)
    racks = "".join(f"""<g transform="translate(0 {y})">
{plate(117,28)}
<path d="M-45 13l26 12" stroke="#fff1d2" stroke-width="2" stroke-dasharray="2 3"/>
{spark(35,18,2)}{spark(43,14,2)}
</g>""" for y in (7, -18, -43))
    art = f"""{stars(950,222)}
<rect width="950" height="222" fill="url(#dots)"/>
<path d="M315 91H635" stroke="#d9ac66" stroke-opacity=".4"/>
<path d="M315 91H635" stroke="#ffebba" stroke-width="2" stroke-dasharray="23 157" class="trace" style="animation-duration:6s"/>
<path d="M622 82l13 9 -13 9" fill="none" stroke="#d9ac66" stroke-width="2"/>
{label(475,74,"MODEL",15,GOLD,mono=True,tracking=3,anchor="middle")}
<g transform="translate(219 91)">
<circle r="120" fill="url(#halo)" opacity=".5"/>
<g transform="translate(0 27)">{plate(165)}</g>
<g class="drift"><path d="{edges}" stroke="#edcb8f" stroke-opacity=".51"/>{nodes}</g>
</g>
<g transform="translate(731 91)">
<circle r="120" fill="url(#halo)" opacity=".5"/>
<g transform="translate(0 27)">{plate(165)}</g>
<g class="drift" style="animation-delay:-3s">{racks}</g>
</g>
{label(219,193,"ORION",26,IVORY,bold=True,tracking=2,anchor="middle")}
{label(731,193,"SENTINEL",26,IVORY,bold=True,tracking=2,anchor="middle")}"""
    panel("plan", "ORION models deployed on SENTINEL", 950, 222, art)


def phases():
    orion = "M251 14L325 28 371 10M325 28L314 52 286 85M325 28L370 77 314 52M304 51L314 52 327 54"
    monitor = "M209 50H236L243 41 255 56 268 37 281 44 295 18 302 46 318 40 336 54 349 25 362 44 375 32 383 36 405 21H420"
    for key, number, title, path, points, blurb in [
        (
            "orion",
            1,
            "Research",
            orion,
            [
                (251, 14),
                (325, 28),
                (371, 10),
                (314, 52),
                (286, 85),
                (370, 77),
                (304, 51),
                (327, 54),
            ],
            "My research playground. Vision models, time series and knowledge graphs glued together with LangGraph agents, so they can reason about factory sensors and images at the same time.",
        ),
        (
            "sentinel",
            2,
            "MLOps",
            monitor,
            [(295, 18), (349, 25), (405, 21)],
            "MLOps on AWS/EKS that deploys models, watches them for drift and rolls back on its own. Infrastructure that doesn't need me awake. That's the plan.",
        ),
    ]:
        lines = textwrap.wrap(blurb, 43, break_on_hyphens=False)
        body = "".join(
            label(21, 107 + i * 23, line, 17, IVORY) for i, line in enumerate(lines)
        )
        bg = (
            stars(420, 155)
            if key == "orion"
            else '<rect width="420" height="140" fill="url(#dots)"/>'
        )
        art = f"""<rect width="420" height="231" fill="url(#paper)"/>
{bg}
<rect width="420" height="231" fill="url(#veil)"/>
<path d="{path}" stroke="#d9ac66" fill="none"/>
{"".join(spark(x,y,2) for x,y in points)}
{label(21,35,key.upper(),23,IVORY,bold=True,tracking=1)}
{label(21,61,f"Phase {number} · {title}",14,GOLD,mono=True)}
<path d="M21 77H230" stroke="#e8c682" opacity=".45"/>
{body}
<path d="M380 45l10 -10m-9 0h9v9" stroke="#faf7f0" fill="none" stroke-width="2" transform="translate(6 24)"/>
"""
        panel("phase-" + key, key.upper() + " · " + blurb, 420, 231, art, CARD_STYLE)


def footer():
    art = f"""{stars(950,156)}
{ribbons(950,134,34)}
{label(475,67,"All according to plan.",42,IVORY,bold=True,tracking=-1.7,anchor="middle")}
{label(475,99,"thanks for scrolling. you were under Kyōka Suigetsu the whole time.",16,GOLD,mono=True,anchor="middle")}
"""
    panel("footer", "All according to plan.", 950, 156, art)


CONTRIB_QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{weeks{contributionDays{date weekday contributionCount}}}}}}"""


def fetch_contrib(login="yassirHam"):
    output = subprocess.run(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={CONTRIB_QUERY}",
            "-f",
            f"login={login}",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(output)["data"]["user"]["contributionsCollection"][
        "contributionCalendar"
    ]["weeks"]


def building(x, y, count, peak):
    height = 3 if not count else 9 + 109 * (count / peak) ** 0.64
    top = "#34322d" if not count else "url(#metal)"
    left = "#211f1d" if not count else "#705437"
    right = "#191918" if not count else "#3f3225"
    lights = ""
    if count:
        windows = "".join(f"M1 {k}l13 .6" for k in range(5, int(height) - 1, 5))
        lights = f'<path d="{windows}" stroke="#ffe2a5" stroke-width="1.6" stroke-dasharray="2 1.5" opacity=".8"/>'
        if count >= peak * 0.4:
            lights += spark(12, -5, 2)
    return f"""<g transform="translate({f(x)} {f(y-height)})">
<path d="M0 0l9 -9 15 1 -9 9Z" fill="{top}" stroke="#fceabe" stroke-opacity=".18" stroke-width=".65"/>
<path d="M0 0l15 1v{f(height)}l-15 -1Z" fill="{left}"/>
<path d="M15 1l9 -9v{f(height)}l-9 9Z" fill="{right}"/>
{lights}</g>"""


def contrib_city(weeks):
    days = [
        (i, d["weekday"], d["contributionCount"])
        for i, week in enumerate(weeks)
        for d in week["contributionDays"]
    ]
    total = sum(count for _, _, count in days)
    active = sum(count > 0 for _, _, count in days)
    peak = max(count for _, _, count in days)
    last = date.fromisoformat(weeks[-1]["contributionDays"][-1]["date"])
    first = date.fromisoformat(weeks[0]["contributionDays"][0]["date"])
    period = f"{first:%d %b %Y} – {last:%d %b %Y}"
    art = [
        stars(950, 250),
        '<ellipse cx="480" cy="245" rx="500" ry="142" fill="url(#halo)" opacity=".4"/>',
    ]
    for x, value, title in [
        (38, total, "Contributions"),
        (365, active, "Active days"),
        (698, peak, "Best day"),
    ]:
        art.append(label(x, 62, value, 44, GOLD, bold=True, tracking=-2))
        art.append(label(x, 87, title, 17, SAND, mono=True))
    for week, day, count in sorted(days, key=lambda cell: (cell[1], cell[0])):
        x = (950 - len(weeks) * 15 - 63) / 2 + week * 15 + (6 - day) * 9
        y = 187 + week + day * 9
        art.append(building(x, y, count, peak))
    art.append(label(475, 330, period, 16, SAND, mono=True, anchor="middle"))
    panel(
        "contrib-city",
        f"{total} contributions · {active} active days · {peak} best day · {period}",
        950,
        354,
        "\n".join(art),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--activity", action="store_true", help="Also refresh Commit City via gh"
    )
    args = parser.parse_args()
    hero()
    links()
    plan()
    phases()
    stack()
    about()
    for project in PROJECTS:
        card(*project)
    footer()
    if args.activity:
        contrib_city(fetch_contrib())
