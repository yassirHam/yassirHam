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
CHARSET = "".join(chr(c) for c in range(32, 127)) + "·→ōŌ–—’×é°"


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


STACK = [
    (
        "LANGUAGES",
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
        "AI + DATA",
        [
            ("pytorch", "PyTorch"),
            ("sklearn", "scikit-learn"),
            ("postgres", "PostgreSQL"),
            ("mysql", "MySQL"),
            ("selenium", "Selenium"),
        ],
    ),
    (
        "BACKEND",
        [
            ("fastapi", "FastAPI"),
            ("spring", "Spring Boot"),
            ("rabbitmq", "RabbitMQ"),
            ("git", "Git"),
            ("linux", "Linux"),
        ],
    ),
    (
        "CLOUD + OPS",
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


def plate(width, depth=12, lit=False):
    scale = width / 200
    surface = "metal" if lit else "glass"
    return f"""<g transform="scale({scale})" stroke-linejoin="round">
<path d="M-100 0L0 47 100 0v{depth}L0 {47+depth} -100 {depth}Z" fill="url(#edge)" stroke="#d9ac66" stroke-width=".7"/>
<path d="M-100 0L0 47 100 0 0 -47Z" fill="url(#{surface})" stroke="#fceabe" stroke-width="1.3"/>
<path d="M-87 0L0 41 87 0 0 -41Z" fill="none" stroke="#fff4dc" stroke-opacity=".38"/>
<path d="M-98 5L0 51 98 5" fill="none" stroke="#ffe6b3" opacity=".45"/>
</g>"""


def stack():
    art = [
        '<rect width="320" height="500" fill="url(#dots)"/>',
        '<path d="M82 76V425M154 47V445M226 76V425" stroke="#d9ac66" stroke-dasharray="4 6" opacity=".65"/>',
    ]
    mobile = ['<rect width="155" height="500" fill="url(#dots)"/>']
    symbols = [
        '<path d="M-20 -18l-24 18 24 18M20 -18l24 18 -24 18M10 -26l-20 52"/>',
        '<ellipse rx="31" ry="13" cy="-15"/><path d="M-31 -15v31a31 13 0 0 0 62 0v-31M-31 0a31 13 0 0 0 62 0"/>',
        '<path d="M-29 -9h58v-16h-58zM-29 9h58v16h-58zM-22 -17h6m-6 34h6"/>',
        '<path d="M-22 19a17 17 0 0 1 -1 -34a24 24 0 0 1 45 3a16 16 0 0 1 0 31Z"/>',
    ]
    for i, ((title, tools), symbol) in enumerate(zip(STACK, symbols)):
        y = 75 + 116 * i
        layer = f"""<g transform="translate(154 {y})">
<ellipse rx="150" ry="71" fill="url(#halo)" opacity=".5"/>
{plate(234,14,i==0)}
<g transform="matrix(.95 .44 -.95 .44 0 0)" fill="none" stroke="{'#241f19' if i==0 else GOLD}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">{symbol}</g>
<path d="M-73 30l14 6.6m7 3.4 5 2.4" stroke="#fff6db" stroke-width="3" class="pulse"/>
</g>"""
        art.insert(2, layer)
        mobile.append(f'<g transform="translate(0 {y*.5}) scale(.5)">{layer}</g>')
        mobile.append(label(160, y - 30, title, 16, GOLD, mono=True, tracking=1))
        names = [name for _, name in tools]
        for row in range(2):
            mobile.append(
                label(
                    160,
                    y + row * 27,
                    " · ".join(names[row * 3 : row * 3 + 3]),
                    17,
                    IVORY,
                )
            )
        if i < 3:
            mobile.append(f'<path d="M160 {y+53}h281" stroke="#d6d2c4" opacity=".18"/>')
        art.append(
            f'<path d="M271 {y}h25l24 -24h32" fill="none" stroke="#d9ac66"/>'
            + spark(271, y)
        )
        art.append(label(368, y - 18, title, 17, GOLD, mono=True, tracking=1.7))
        for j, (key, name) in enumerate(tools):
            x = 405 + 94 * j
            icon = base64.b64encode(
                (ASSETS / "icons" / (key + ".svg")).read_bytes()
            ).decode()
            art.append(
                f'<image href="data:image/svg+xml;base64,{icon}" x="{x-18}" y="{y-5}" width="36" height="36"/>'
            )
            art.append(label(x, y + 51, name, 15, IVORY, bold=True, anchor="middle"))
        if i < 3:
            art.append(f'<path d="M368 {y+71}h550" stroke="#d6d2c4" opacity=".17"/>')
    panel("stack-mobile", "My stack", 466, 500, "\n".join(mobile))
    panel("stack", "My stack", 950, 500, "\n".join(art))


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


def card(key, title, sub, blurb, tags):
    lines = textwrap.wrap(blurb, 44, break_on_hyphens=False)
    body = "".join(
        label(21, 147 + 23 * i, line, 17, SAND) for i, line in enumerate(lines)
    )
    art = f"""<rect x="256" width="164" height="121" fill="url(#dots)"/>
<circle cx="344" cy="64" r="104" fill="url(#halo)" opacity=".44"/>
<g transform="translate(343 60) scale(.90)">{sculpture(key)}</g>
{label(20,59,title,30,IVORY,bold=True,tracking=-1)}
{label(21,88,sub,14,GOLD,mono=True)}
{body}
<path d="M21 214h378" stroke="#d6d2c4" opacity=".22"/>
{label(21,241," · ".join(tags),13,IVORY,mono=True)}
<path d="M381 243l13 -13m-12 0h12v12" stroke="#e8c682" fill="none" stroke-width="2"/>
"""
    panel("card-" + key, title + " · " + sub, 420, 259, art)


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
    stack()
    for project in PROJECTS:
        card(*project)
    footer()
    if args.activity:
        contrib_city(fetch_contrib())
