#!/usr/bin/env python3
"""Build the animated SVGs for the bator GitHub profile README.

Outputs (in assets/):
  banner.svg      title card
  tram-line.svg   the last 12 months of contributions as a tram line
  departures.svg  latest releases / pushes of public repos as a departure board

Data comes from the GitHub API (GITHUB_TOKEN or GH_TOKEN env var), or from a
JSON snapshot given with --data (used for local previews).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

USER = "bator"
DISPLAY_NAME = "crusand"
API = "https://api.github.com"
TZ = ZoneInfo("Europe/Budapest")

# palette
BG = "#0f1722"
BG_2 = "#16212f"
INK = "#e8edf3"
MUTED = "#8b98a9"
TRACK = "#3a4656"
YELLOW = "#ffd23f"   # tram yellow
AMBER = "#ffb000"    # departure board LEDs
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"


# --------------------------------------------------------------------------- data

def _req(url: str, token: str | None, body: dict | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-builder"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as r:
        return json.load(r)


def fetch(token: str | None) -> dict:
    q = """query($u:String!){user(login:$u){contributionsCollection{
      restrictedContributionsCount
      contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    cc = _req(f"{API}/graphql", token, {"query": q, "variables": {"u": USER}})["data"]["user"]["contributionsCollection"]
    weeks = [
        {"start": w["contributionDays"][0]["date"], "count": sum(d["contributionCount"] for d in w["contributionDays"])}
        for w in cc["contributionCalendar"]["weeks"]
    ]
    repos = [r for r in _req(f"{API}/users/{USER}/repos?per_page=100&sort=pushed", token) if not r["fork"] and not r["archived"] and r["name"] != USER]
    board = []
    for r in repos:
        rels = [x for x in _req(f"{API}/repos/{USER}/{r['name']}/releases?per_page=20", token) if not x["draft"]]
        stable = next((x for x in rels if not x["prerelease"]), None)
        pre = next((x for x in rels if x["prerelease"]), None)
        head = _req(f"{API}/repos/{USER}/{r['name']}/commits?per_page=1&sha={r['default_branch']}", token)[0]
        board.append({
            "repo": r["name"],
            "stable": {"tag": stable["tag_name"], "at": stable["published_at"]} if stable else None,
            "pre": {"tag": pre["tag_name"], "at": pre["published_at"]} if pre else None,
            "head": {"sha": head["sha"][:7], "at": head["commit"]["committer"]["date"]},
        })
    return {
        "total": cc["contributionCalendar"]["totalContributions"],
        "private": cc["restrictedContributionsCount"],
        "weeks": weeks,
        "board": board,
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }


# ------------------------------------------------------------------------ helpers

def num(n: int) -> str:
    """Thousands with a thin space: 4 744."""
    return f"{n:,}".replace(",", " ")


def mix(a: str, b: str, t: float) -> str:
    a_, b_ = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a_, b_))


# ------------------------------------------------------------------------- banner

def banner() -> str:
    """Tram destination sign: route badge + LED dot-matrix name + scrolling ticker."""
    w, h = 880, 200
    px, py, pw, ph = 196, 30, 652, 140          # LED panel
    ticker = "HOMELAB  ·  HOME ASSISTANT  ·  HUNGARIAN TRANSIT DATA  ·  GTFS  ·  ESP32  ·  "
    tick_w = len(ticker) * 15.6                  # monospace advance at font-size 26
    led_on, led_off = AMBER, "#2a2112"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <defs>
    <pattern id="dots" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="3" cy="3" r="2.2" fill="#fff"/>
    </pattern>
    <pattern id="dotsS" width="4" height="4" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1.45" fill="#fff"/>
    </pattern>
    <pattern id="offS" width="4" height="4" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1.45" fill="{led_off}"/>
    </pattern>
    <pattern id="off" width="6" height="6" patternUnits="userSpaceOnUse">
      <circle cx="3" cy="3" r="2.2" fill="{led_off}"/>
    </pattern>
    <mask id="mBig"><rect x="{px}" y="{py}" width="{pw}" height="92" fill="url(#dots)"/></mask>
    <mask id="mSmall"><rect x="{px}" y="{py + 96}" width="{pw}" height="40" fill="url(#dotsS)"/></mask>
    <clipPath id="panel"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6"/></clipPath>
    <filter id="glow" x="-5%" y="-20%" width="110%" height="140%">
      <feGaussianBlur stdDeviation="1.6" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <!-- sign housing -->
  <rect width="{w}" height="{h}" rx="16" fill="#1c2633"/>
  <rect x="8" y="8" width="{w - 16}" height="{h - 16}" rx="11" fill="#0a0d11"/>

  <!-- route badge with a tram pictogram -->
  <rect x="32" y="{py}" width="140" height="{ph}" rx="10" fill="{YELLOW}"/>
  <g fill="#14181e" transform="translate(102 {py + ph / 2})">
    <path d="M-10,-44 l20,0 M-6,-44 l6,-10 l6,10" stroke="#14181e" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
    <rect x="-34" y="-36" width="68" height="62" rx="12"/>
    <rect x="-26" y="-28" width="52" height="24" rx="5" fill="{YELLOW}"/>
    <circle cx="-20" cy="12" r="5" fill="{YELLOW}"/><circle cx="20" cy="12" r="5" fill="{YELLOW}"/>
    <path d="M-26,26 l-10,14 M26,26 l10,14" stroke="#14181e" stroke-width="5" stroke-linecap="round"/>
  </g>

  <!-- LED panel: unlit grid, lit name, scrolling ticker -->
  <g clip-path="url(#panel)">
    <rect x="{px}" y="{py}" width="{pw}" height="{ph}" fill="#050607"/>
    <rect x="{px}" y="{py}" width="{pw}" height="92" fill="url(#off)"/>
    <g mask="url(#mBig)" filter="url(#glow)">
      <text x="{px + pw / 2}" y="{py + 76}" text-anchor="middle" font-family="{MONO}" font-size="76" font-weight="800" letter-spacing="10" fill="{led_on}">CRUSAND</text>
    </g>
    <rect x="{px}" y="{py + 98}" width="{pw}" height="{ph - 98}" fill="url(#offS)"/>
    <line x1="{px + 14}" y1="{py + 96}" x2="{px + pw - 14}" y2="{py + 96}" stroke="#1a1d22" stroke-width="1"/>
    <g mask="url(#mSmall)" filter="url(#glow)">
      <text y="{py + 128}" font-family="{MONO}" font-size="26" font-weight="700" fill="{led_on}" xml:space="preserve">
        <tspan x="{px}">{ticker}{ticker}</tspan>
        <animateTransform attributeName="transform" type="translate" from="0 0" to="{-tick_w:.1f} 0" dur="{tick_w / 45:.1f}s" repeatCount="indefinite"/>
      </text>
    </g>
  </g>
  <rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="none" stroke="#252a31" stroke-width="2"/>
</svg>
"""


# ---------------------------------------------------------------------- tram line

def tram_line(data: dict) -> str:
    w, h = 880, 268
    x0, x1 = 56, w - 40
    base = 222                    # track y
    max_bar = 118
    dur = 14                      # seconds per loop
    weeks = data["weeks"]
    n = len(weeks)
    step = (x1 - x0) / (n - 1)
    peak_i = max(range(n), key=lambda i: weeks[i]["count"])
    peak = max(weeks[peak_i]["count"], 1)

    # timeline: tram enters at T_IN, passes stop i at T_IN + span*i/(n-1), leaves, then all reset at T_RESET
    T_IN, T_OUT, T_RESET = 0.04, 0.80, 0.96
    span = T_OUT - T_IN

    bars, dots = [], []
    for i, wk in enumerate(weeks):
        x = x0 + i * step
        c = wk["count"]
        ratio = math.sqrt(c / peak) if c else 0
        bh = max(ratio * max_bar, 3)           # zero weeks get a stub
        col = mix("#4a5a70", YELLOW, ratio) if c else "#2c3746"
        t = T_IN + span * i / (n - 1)
        kt = f"0;{t:.4f};{min(t + 0.012, 0.95):.4f};{T_RESET};1"
        anim = f'<animate attributeName="opacity" values=".18;.18;1;1;.18" keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'
        bars.append(
            f'<rect x="{x - step * 0.36:.1f}" y="{base - 10 - bh:.1f}" width="{step * 0.72:.1f}" height="{bh:.1f}" rx="1.5" fill="{col}" opacity=".18">{anim}</rect>'
        )
        if c:
            dots.append(
                f'<circle cx="{x:.1f}" cy="{base}" r="2.6" fill="{BG}" stroke="{col}" stroke-width="1.6" opacity=".18">{anim}</circle>'
            )

    # month labels where a month starts
    labels, seen, last_x = [], None, -99.0
    for i, wk in enumerate(weeks):
        d = dt.date.fromisoformat(wk["start"])
        d_end = d + dt.timedelta(days=6)
        m = d_end.month if d_end.day <= 7 else d.month
        if m != seen:
            seen = m
            lx = x0 + i * step
            if i < n - 2 and lx - last_x > 34:
                last_x = lx
                labels.append(
                    f'<text x="{x0 + i * step:.1f}" y="{base + 28}" font-family="{FONT}" font-size="11" fill="{MUTED}">{dt.date(2000, m, 1).strftime("%b")}</text>'
                )

    # peak annotation
    px = x0 + peak_i * step
    ph = math.sqrt(weeks[peak_i]["count"] / peak) * max_bar
    peak_label = (
        f'<text x="{px:.1f}" y="{base - 18 - ph:.1f}" text-anchor="end" font-family="{FONT}" font-size="12" fill="{INK}">'
        f'peak <tspan font-weight="700">{num(weeks[peak_i]["count"])}</tspan> / week</text>'
    )

    # the tram: front at local x=0, so translate == position of its nose
    tram = f"""<g>
      <animateTransform attributeName="transform" type="translate" dur="{dur}s" repeatCount="indefinite"
        values="{x0 - 140},0; {x0},0; {x1},0; {w + 120},0; {w + 120},0" keyTimes="0;{T_IN};{T_OUT};{T_RESET - 0.04};1"/>
      <path d="M-56,{base - 30} l12,-10 l-8,-9 m-8,0 h18" fill="none" stroke="{MUTED}" stroke-width="1.6" stroke-linejoin="round"/>
      <rect x="-104" y="{base - 30}" width="104" height="24" rx="6" fill="{YELLOW}"/>
      <rect x="-104" y="{base - 12}" width="104" height="5" fill="#d9a400"/>
      <g fill="{BG}" opacity=".85">
        <rect x="-98" y="{base - 26}" width="14" height="9" rx="2"/><rect x="-80" y="{base - 26}" width="14" height="9" rx="2"/>
        <rect x="-62" y="{base - 26}" width="14" height="9" rx="2"/><rect x="-44" y="{base - 26}" width="14" height="9" rx="2"/>
        <path d="M-26,{base - 26} h18 l6,9 h-24 z"/>
      </g>
      <circle cx="-86" cy="{base - 4}" r="3.4" fill="{BG}" stroke="{MUTED}"/><circle cx="-20" cy="{base - 4}" r="3.4" fill="{BG}" stroke="{MUTED}"/>
      <circle cx="-2" cy="{base - 9}" r="1.8" fill="#fff"/>
    </g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" rx="14" fill="{BG}"/>
  <text x="{x0 - 8}" y="52" font-family="{FONT}" font-size="34" font-weight="700" fill="{INK}">{num(data["total"])}</text>
  <text x="{x0 - 6}" y="74" font-family="{FONT}" font-size="13" fill="{MUTED}">contributions in the last 12 months · {num(data["private"])} in private repos</text>
  <text x="{w - 40}" y="52" text-anchor="end" font-family="{FONT}" font-size="12" fill="{MUTED}">one stop = one week</text>
  <line x1="{x0 - 20}" y1="{base}" x2="{x1 + 20}" y2="{base}" stroke="{TRACK}" stroke-width="3" stroke-linecap="round"/>
  {''.join(bars)}
  {''.join(dots)}
  {peak_label}
  {''.join(labels)}
  {tram}
</svg>
"""


# --------------------------------------------------------------------- departures

def _local(iso: str) -> dt.datetime:
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ)


def board_rows(data: dict) -> list[dict]:
    """One row per repo: when, where, which version, and what state it is in."""
    slack = dt.timedelta(minutes=15)   # release jobs may commit just after tagging
    rows = []
    for b in data["board"]:
        head_at = _local(b["head"]["at"])
        st, pre = b.get("stable"), b.get("pre")
        st_at = _local(st["at"]) if st else None
        pre_at = _local(pre["at"]) if pre else None
        if pre and (not st_at or pre_at > st_at) and head_at <= pre_at + slack:
            row = ("BOARDING", pre["tag"].split("-")[0], pre_at)
        elif st and head_at <= st_at + slack:
            row = ("DEPARTED", st["tag"], st_at)
        else:
            row = ("EN ROUTE", b["head"]["sha"], head_at)
        rows.append({"repo": b["repo"], "status": row[0], "flight": row[1], "at": row[2]})
    return sorted(rows, key=lambda r: r["at"], reverse=True)


FLAP_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-:"
STATUS_INK = {"DEPARTED": "#4ade80", "BOARDING": AMBER, "EN ROUTE": "#7cc4ff"}


def departures(data: dict) -> str:
    """Split-flap departure board: every character is a flap that spins once on load."""
    import random
    rnd = random.Random(json.dumps(data["board"], sort_keys=True))   # same SVG for the same data
    now = dt.datetime.fromisoformat(data["generated"]).astimezone(TZ)
    rows = board_rows(data)

    cw, ch, gap = 17, 30, 2                          # flap size
    step = cw + gap
    cols = [("TIME", 6), ("DESTINATION", 19), ("FLIGHT", 8), ("REMARKS", 8)]
    col_gap = 16
    x0, top, row_h = 26, 54, ch + 10
    xs, x = [], x0
    for _, n in cols:
        xs.append(x)
        x += n * step + col_gap
    w = 880
    h = top + row_h * len(rows) + 14

    flaps = []
    for ri, r in enumerate(rows):
        when = r["at"].strftime("%H:%M") if r["at"].date() == now.date() else r["at"].strftime("%d %b").upper()
        cells = [when, r["repo"].upper(), r["flight"].upper(), r["status"]]
        inks = [INK, INK, AMBER, STATUS_INK[r["status"]]]
        y = top + ri * row_h
        for ci, (text, ink) in enumerate(zip(cells, inks)):
            n = cols[ci][1]
            text = text[:n].ljust(n)
            for k, c in enumerate(text):
                cx = xs[ci] + k * step
                spins = rnd.randint(4, 9)
                strip = [rnd.choice(FLAP_CHARS) for _ in range(spins)] + [c]
                delay = 0.15 + ri * 0.12 + (ci * 4 + k) * 0.025
                glyphs = "".join(
                    f'<text x="{cw / 2}" y="{(i + 1) * ch - 8}" text-anchor="middle">{escape(g) if g != " " else ""}</text>'
                    for i, g in enumerate(strip)
                )
                flaps.append(
                    f'<rect x="{cx}" y="{y}" width="{cw}" height="{ch}" rx="2.5" fill="url(#flap)"/>'
                    f'<svg x="{cx}" y="{y}" width="{cw}" height="{ch}" fill="{ink}">'
                    f'<g>{glyphs}<animateTransform attributeName="transform" type="translate" calcMode="discrete" '
                    f'values="{";".join(f"0 {-i * ch}" for i in range(spins + 1))}" '
                    f'begin="{delay:.2f}s" dur="{0.07 * (spins + 1):.2f}s" fill="freeze"/></g></svg>'
                    f'<rect x="{cx}" y="{y + ch / 2 - 0.6}" width="{cw}" height="1.2" fill="#05070a"/>'
                )
    heads = "".join(
        f'<text x="{xs[i]}" y="38" font-family="{FONT}" font-size="11" font-weight="700" letter-spacing="1.6" fill="{MUTED}">{name}</text>'
        for i, (name, _) in enumerate(cols)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <style>.f text{{font-family:{MONO};font-size:19px;font-weight:700}}</style>
  <defs>
    <linearGradient id="flap" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#262b33"/><stop offset=".5" stop-color="#1c2027"/>
      <stop offset=".5" stop-color="#16191f"/><stop offset="1" stop-color="#20242b"/>
    </linearGradient>
  </defs>
  <rect width="{w}" height="{h}" rx="14" fill="#0b0f14"/>
  {heads}
  <g class="f">{''.join(flaps)}</g>
</svg>
"""


# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="read a JSON snapshot instead of calling the API")
    ap.add_argument("--dump", help="write the fetched data to this JSON file")
    ap.add_argument("--out", default="assets")
    a = ap.parse_args()

    if a.data:
        data = json.loads(Path(a.data).read_text())
    else:
        data = fetch(os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"))
    if a.dump:
        Path(a.dump).write_text(json.dumps(data, indent=1))

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "banner.svg").write_text(banner())
    (out / "tram-line.svg").write_text(tram_line(data))
    (out / "departures.svg").write_text(departures(data))


if __name__ == "__main__":
    main()
