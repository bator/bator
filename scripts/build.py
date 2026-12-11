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

USER = "bator"
DISPLAY_NAME = "crusand"
API = "https://api.github.com"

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
    events = []
    for r in repos:
        rels = _req(f"{API}/repos/{USER}/{r['name']}/releases?per_page=3", token)
        for rel in rels:
            if not rel["draft"]:
                events.append({"kind": "release", "label": rel["tag_name"], "repo": r["name"], "at": rel["published_at"]})
        events.append({"kind": "push", "label": "push", "repo": r["name"], "at": r["pushed_at"]})
    return {
        "total": cc["contributionCalendar"]["totalContributions"],
        "private": cc["restrictedContributionsCount"],
        "weeks": weeks,
        "events": events,
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }


# ------------------------------------------------------------------------ helpers

def num(n: int) -> str:
    """Thousands with a thin space: 4 744."""
    return f"{n:,}".replace(",", " ")


def mix(a: str, b: str, t: float) -> str:
    a_, b_ = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a_, b_))


def ago(iso: str, now: dt.datetime) -> str:
    d = now - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    m = int(d.total_seconds() // 60)
    if m < 60:
        return f"{max(m, 1)} min"
    if m < 60 * 24:
        return f"{m // 60} h"
    days = m // (60 * 24)
    return f"{days} day" if days == 1 else f"{days} days"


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

def departures(data: dict, rows: int = 5) -> str:
    now = dt.datetime.fromisoformat(data["generated"])
    ev = sorted(data["events"], key=lambda e: e["at"], reverse=True)
    # one row per repo+kind, newest first
    seen, picked = set(), []
    for e in ev:
        key = (e["repo"], e["kind"])
        if key in seen:
            continue
        seen.add(key)
        picked.append(e)
        if len(picked) == rows:
            break

    w = 880
    row_h = 38
    top = 70
    h = top + row_h * len(picked) + 22
    cols = (40, 210, 720)
    out = []
    for i, e in enumerate(picked):
        y = top + i * row_h
        fill = AMBER if e["kind"] == "release" else "#c9d2dd"
        badge_w = 12 + 9.6 * len(e["label"])
        out.append(
            f'<rect x="{cols[0]}" y="{y - 4}" width="{w - 80}" height="{row_h - 6}" rx="6" fill="{BG_2 if i % 2 == 0 else BG}"/>'
            f'<rect x="{cols[0] + 10}" y="{y + 3}" width="{badge_w:.0f}" height="20" rx="4" fill="{fill}"/>'
            f'<text x="{cols[0] + 16}" y="{y + 18}" font-family="{MONO}" font-size="14" font-weight="700" fill="{BG}">{escape(e["label"])}</text>'
            f'<text x="{cols[1]}" y="{y + 18}" font-family="{MONO}" font-size="16" fill="{AMBER}">{escape(e["repo"])}</text>'
            f'<text x="{w - 56}" y="{y + 18}" text-anchor="end" font-family="{MONO}" font-size="15" fill="{AMBER}">{ago(e["at"], now)}</text>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <rect width="{w}" height="{h}" rx="14" fill="#0b0f14"/>
  <text x="{cols[0] + 10}" y="40" font-family="{FONT}" font-size="12" font-weight="700" letter-spacing="1.5" fill="{MUTED}">LINE</text>
  <text x="{cols[1]}" y="40" font-family="{FONT}" font-size="12" font-weight="700" letter-spacing="1.5" fill="{MUTED}">DESTINATION</text>
  <text x="{w - 56}" y="40" text-anchor="end" font-family="{FONT}" font-size="12" font-weight="700" letter-spacing="1.5" fill="{MUTED}">DEPARTED</text>
  <circle cx="{w - 40}" cy="36" r="4" fill="{AMBER}"><animate attributeName="opacity" values="1;.2;1" dur="1.6s" repeatCount="indefinite"/></circle>
  {''.join(out)}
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
