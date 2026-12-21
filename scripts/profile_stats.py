#!/usr/bin/env python3
"""Draw the profile's stats card from GitHub's API: no third-party services.

    GITHUB_TOKEN=... python3 scripts/profile_stats.py [user]

Writes assets/stats-dark.svg and assets/stats-light.svg. Only the standard
library, so the workflow needs no setup step. Output depends only on the data,
so an unchanged day makes no commit.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape

USER = sys.argv[1] if len(sys.argv) > 1 else "DVS-code"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
SKIP_REPOS = {USER}  # the profile repo itself
SKIP_LANGUAGES = {"FM-loader"}  # counted everywhere except the language bar

QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { name stargazerCount forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}"""

THEMES = {
    "dark": {"bg": "#0d0a1a", "line": "#2a1f4a", "text": "#ede9fe", "dim": "#a397c4",
             "empty": "#1c1534", "ramp": ["#3b2470", "#5b34b0", "#8b5cf6", "#c4b5fd"]},
    "light": {"bg": "#ffffff", "line": "#e4dcf7", "text": "#1e1636", "dim": "#6b5f8a",
              "empty": "#efeaf9", "ramp": ["#d8ccf7", "#a78bfa", "#7c3aed", "#4c1d95"]},
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"


def fetch(token):
    req = urllib.request.Request("https://api.github.com/graphql", method="POST",
                                 data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GitHub API: {body['errors'][0].get('message')}")
    return body["data"]["user"]


def summarise(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    repos = [r for r in user["repositories"]["nodes"] if r["name"] not in SKIP_REPOS]
    # Streaks: today doesn't break one until it is over.
    counts = [d["contributionCount"] for d in days]
    current = 0
    for i, c in enumerate(reversed(counts)):
        if c:
            current += 1
        elif i:
            break
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    langs = {}
    for r in repos:
        if r["name"] in SKIP_LANGUAGES:
            continue
        for e in r["languages"]["edges"]:
            name = e["node"]["name"]
            size, color = langs.get(name, (0, e["node"]["color"] or "#8b8b8b"))
            langs[name] = (size + e["size"], color)
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])
    total = sum(s for _, (s, _) in top) or 1
    shown = [(n, s / total, c) for n, (s, c) in top[:5]]
    rest = 1 - sum(p for _, p, _ in shown)
    if rest > 0.005:
        shown.append(("Other", rest, "#8b8b8b"))
    return {
        "stars": sum(r["stargazerCount"] for r in repos),
        "forks": sum(r["forkCount"] for r in repos),
        "repos": len(repos),
        "contributions": cal["totalContributions"],
        "current": current, "longest": longest,
        "weeks": [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]],
        "languages": shown,
    }


def level(count, peak):
    if not count:
        return -1
    return min(3, int(4 * (count - 1) / max(1, peak)))


def card(s, theme):
    t = THEMES[theme]
    W, P = 840, 28
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="300" viewBox="0 0 {W} 300" role="img" '
           f'aria-label="{s["stars"]} stars, {s["repos"]} public repos, {s["contributions"]} contributions in the last year">',
           f'<style>text{{font-family:{FONT}}} .n{{font-size:30px;font-weight:700;fill:{t["text"]}}} '
           f'.l{{font-size:13px;fill:{t["dim"]}}} .s{{font-size:12px;fill:{t["dim"]}}} '
           '.c{animation:in .6s ease-out backwards} @keyframes in{from{opacity:0}} '
           '@media (prefers-reduced-motion:reduce){.c{animation:none}}</style>',
           f'<rect x=".5" y=".5" width="{W - 1}" height="299" rx="14" fill="{t["bg"]}" stroke="{t["line"]}"/>']
    # Headline numbers
    stats = [(f'{s["stars"]:,}', "stars"), (f'{s["repos"]}', "public repos"),
             (f'{s["contributions"]:,}', "contributions, last year"), (f'{s["current"]}', f'day streak · best {s["longest"]}')]
    col = (W - 2 * P) / len(stats)
    for i, (n, label) in enumerate(stats):
        x = P + i * col
        out.append(f'<text class="n" x="{x:.0f}" y="62">{escape(n)}</text><text class="l" x="{x:.0f}" y="84">{escape(label)}</text>')
    # Contribution calendar: one square per day, newest week on the right
    weeks = s["weeks"][-53:]
    peak = max((c for w in weeks for _, c in w), default=0)
    size, gap = 11, 3
    gx = (W - len(weeks) * (size + gap) + gap) / 2
    for wi, w in enumerate(weeks):
        for d, (date, c) in enumerate(w):
            lv = level(c, peak)
            fill = t["empty"] if lv < 0 else t["ramp"][lv]
            delay = f' style="animation-delay:{wi * 12}ms"' if lv >= 0 else ""
            out.append(f'<rect class="c"{delay} x="{gx + wi * (size + gap):.1f}" y="{112 + d * (size + gap)}" '
                       f'width="{size}" height="{size}" rx="2.5" fill="{fill}"><title>{date}: {c}</title></rect>')
    # Months under the calendar
    seen = None
    for wi, w in enumerate(weeks):
        month = dt.date.fromisoformat(w[0][0]).strftime("%b")
        if month != seen and wi < len(weeks) - 2:
            if seen is not None:
                out.append(f'<text class="s" x="{gx + wi * (size + gap):.1f}" y="226">{month}</text>')
            seen = month
    # Languages: one bar, then a legend
    bx, bw, x = P, W - 2 * P, P
    out.append(f'<clipPath id="bar"><rect x="{bx}" y="246" width="{bw}" height="8" rx="4"/></clipPath><g clip-path="url(#bar)">')
    for name, share, color in s["languages"]:
        out.append(f'<rect x="{x:.1f}" y="246" width="{max(0, bw * share - 2):.1f}" height="8" fill="{color}"/>')
        x += bw * share
    out.append('</g>')
    x = P
    for name, share, color in s["languages"]:
        label = f"{name} {share * 100:.0f}%"
        out.append(f'<circle cx="{x + 5}" cy="276" r="5" fill="{color}"/><text class="l" x="{x + 15}" y="280">{escape(label)}</text>')
        x += 30 + 7.6 * len(label)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN")
    s = summarise(fetch(token))
    os.makedirs(OUT, exist_ok=True)
    for theme in THEMES:
        path = os.path.join(OUT, f"stats-{theme}.svg")
        with open(path + ".tmp", "w") as f:
            f.write(card(s, theme))
        os.replace(path + ".tmp", path)
    print(f'{s["stars"]} stars, {s["repos"]} repos, {s["contributions"]} contributions, streak {s["current"]}/{s["longest"]}, '
          + ", ".join(f"{n} {p:.0%}" for n, p, _ in s["languages"]))


if __name__ == "__main__":
    main()
