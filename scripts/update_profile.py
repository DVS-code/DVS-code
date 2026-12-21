#!/usr/bin/env python3
"""Keep the profile current from GitHub's API. Standard library only.

    GITHUB_TOKEN=... python3 scripts/update_profile.py

- assets/modloader.svg: the animated "mod loader" console at the top
- README.md: the list between the "lately" markers

Output depends only on the data, so a quiet day makes no commit.
"""
import base64
import datetime as dt
import json
import os
import re
import urllib.request
from html import escape

USER = "DVS-code"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
HIDE = {USER, "xuvo", "FM-loader", "ForzaLink"}  # not tools, or not for show

# Short lines for the console. A repo missing here falls back to its description.
TAGLINES = {
    "Vice-City-Studio": "every GTA VI tool, one app",
    "GTA6Lens": "phone as an in-game camera",
    "Forza-Crypto-Tool": "FH6 save crypto, solved",
    "Neptune": "live tuning for FH6",
    "LunyTunes": "external FH6 mod menu",
    "FH6-Offline-Patcher": "removes the EXE's anti-cheat",
    "HorizonLens-FH6": "GTA6Lens, for Forza",
    "FH6-Badge-Unlocker": "every badge, one click",
    "fh6-livery-swap": "make shared liveries yours",
    "FH6-Character-Converter": "humanoid models into FH6",
    "FH6-DynoLab": "dyno tools",
}
GAME = lambda name: "GTA VI" if name in ("Vice-City-Studio", "GTA6Lens") else "Forza Horizon 6"

QUERY = """query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { name description stargazerCount pushedAt
        defaultBranchRef { target { ... on Commit { messageHeadline committedDate url } } } }
    }
  }
}"""


def fetch(token):
    req = urllib.request.Request("https://api.github.com/graphql", method="POST",
                                 data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "profile-update"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GitHub API: {body['errors'][0].get('message')}")
    return [r for r in body["data"]["user"]["repositories"]["nodes"] if r["name"] not in HIDE]


# ---------------------------------------------------------------- the console

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
CH, LH, PAD = 9.0, 22, 26          # px per character at 15px, line height, padding
NAME_W, TAG_W = 26, 29             # columns


def console(repos):
    by_game = {}
    for r in sorted(repos, key=lambda r: -r["stargazerCount"]):
        by_game.setdefault(GAME(r["name"]), []).append(r)
    stars = sum(r["stargazerCount"] for r in repos)
    newest = max(repos, key=lambda r: r["pushedAt"])
    # (kind, text...) rows; each one appears a little after the last
    rows = [("cmd", f"> scanning github.com/{USER}"),
            ("dim", f"  {len(repos)} mods found, {stars} stars between them"), ("gap",)]
    for game in ("GTA VI", "Forza Horizon 6"):
        rows.append(("head", f"  {game}"))
        for r in by_game.get(game, []):
            tag = TAGLINES.get(r["name"]) or (r["description"] or "").lower()
            tag = tag if len(tag) <= TAG_W else tag[:TAG_W - 1] + "…"
            rows.append(("mod", r["name"], tag, r["stargazerCount"]))
        rows.append(("gap",))
    rows.append(("dim", f"  last patched: {newest['name']}, {newest['pushedAt'][:10]}"))
    rows.append(("end", "> all loaded. press F8 for the menu"))

    width_ch = 2 + 7 + NAME_W + TAG_W + 6
    W = round(PAD * 2 + width_ch * CH)
    top = 56
    H = top + len(rows) * LH + PAD - 4
    logo = base64.b64encode(open(os.path.join(ROOT, "assets", "dvs-logo-white.png"), "rb").read()).decode()

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
           f'aria-label="DVS mod loader: {len(repos)} tools for GTA VI and Forza Horizon 6, {stars} stars">',
           f'''<style>
text{{font-family:{MONO};font-size:15px;fill:#d9d0f5;white-space:pre}}
.dim{{fill:#8b80ad}} .head{{fill:#f4c2ff;font-weight:700}} .cmd,.end{{fill:#ffffff}} .tag{{fill:#a99fcb}}
.star{{fill:#ffd166}} .ok{{fill:#7ee787}} .wait{{fill:#8b80ad}} .title{{fill:#b9aee0;font-size:13px}}
.row{{opacity:0;animation:show .01s linear forwards}}
.wait{{animation:hide .01s linear forwards}} .ok{{opacity:0;animation:show .01s linear forwards}}
.caret{{fill:#c4b5fd;opacity:0;animation:show .01s linear forwards,blink 1.1s steps(1) infinite}}
@keyframes show{{to{{opacity:1}}}} @keyframes hide{{to{{opacity:0}}}} @keyframes blink{{50%{{fill:transparent}}}}
@media (prefers-reduced-motion:reduce){{.row,.ok,.caret{{opacity:1;animation:none}} .wait{{opacity:0;animation:none}}}}
</style>''',
           f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#110c22"/>'
           f'<stop offset="1" stop-color="#1b1236"/></linearGradient></defs>',
           f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="url(#bg)" stroke="#3a2d63"/>',
           f'<path d="M1 36H{W - 1}" stroke="#2b2150"/>',
           f'<image x="{PAD - 4}" y="9" width="34" height="19" href="data:image/png;base64,{logo}"/>',
           f'<text class="title" x="{PAD + 40}" y="23">modloader.log</text>',
           f'<text class="title" x="{W - PAD}" y="23" text-anchor="end">{escape(newest["pushedAt"][:10])}</text>']
    t = 0.35
    for i, row in enumerate(rows):
        y = top + i * LH
        kind = row[0]
        if kind == "gap":
            continue
        if kind == "mod":
            _, name, tag, stars_n = row
            ok_at = t + 0.22
            x = PAD
            out.append(f'<g class="row" style="animation-delay:{t:.2f}s">'
                       f'<text class="wait" x="{x}" y="{y}" style="animation-delay:{ok_at:.2f}s">  [ .. ]</text>'
                       f'<text class="ok" x="{x}" y="{y}" style="animation-delay:{ok_at:.2f}s">  [ ok ]</text>'
                       f'<text x="{x + 9 * CH:.0f}" y="{y}">{escape(name)}</text>'
                       f'<text class="tag" x="{x + (9 + NAME_W) * CH:.0f}" y="{y}">{escape(tag)}</text>'
                       f'<text class="star" x="{W - PAD}" y="{y}" text-anchor="end">★ {stars_n}</text></g>')
            t += 0.16
        else:
            out.append(f'<text class="row {kind}" x="{PAD}" y="{y}" style="animation-delay:{t:.2f}s">{escape(row[1])}</text>')
            if kind == "end":
                out.append(f'<rect class="caret" x="{PAD + len(row[1]) * CH + 4:.0f}" y="{y - 13}" width="9" height="17" '
                           f'style="animation-delay:{t + 0.2:.2f}s"/>')
            t += 0.3 if kind in ("cmd", "head") else 0.18
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- "lately"

def lately(repos, n=5):
    lines = []
    for r in repos[:n]:
        c = (r.get("defaultBranchRef") or {}).get("target") or {}
        if not c.get("messageHeadline"):
            continue
        when = dt.date.fromisoformat(c["committedDate"][:10]).strftime("%-d %b")
        msg = c["messageHeadline"].replace("[", "(").replace("]", ")")
        lines.append(f"- **{r['name']}**: [{msg}]({c['url']}) <sub>{when}</sub>")
    return "\n".join(lines)


def write(path, text):
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)


def main():
    token = os.environ.get("GITHUB_TOKEN") or SystemExit("Set GITHUB_TOKEN")
    if isinstance(token, SystemExit):
        raise token
    repos = fetch(token)
    write(os.path.join(ROOT, "assets", "modloader.svg"), console(repos))
    readme = os.path.join(ROOT, "README.md")
    text = open(readme).read()
    new = re.sub(r"(<!-- lately:start -->\n).*?(<!-- lately:end -->)", lambda m: m.group(1) + lately(repos) + "\n" + m.group(2),
                 text, flags=re.S)
    if new == text and "<!-- lately:start -->" not in text:
        raise SystemExit("README has no lately markers")
    write(readme, new)
    print(f"{len(repos)} tools, {sum(r['stargazerCount'] for r in repos)} stars")


if __name__ == "__main__":
    main()
