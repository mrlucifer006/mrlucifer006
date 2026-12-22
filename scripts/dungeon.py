"""Render a GitHub contribution calendar as an animated dungeon-crawler SVG,
plus a matching player HUD (hero.svg) that shares the same level and XP.

Usage: python scripts/dungeon.py <github-user> <dungeon.svg> [<hero.svg>]

Standard library only. Exits non-zero, writing nothing, if the calendar cannot
be read, so a GitHub markup change never replaces a good panel with a bad one.
"""
import datetime as dt
import math
import re
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 860, 452
HERO_H = 190
PLAYER = "SANJAI M S"
PROFILE = [("ACTIVE CLASS", "R&D/NPD Intern @ Saveon-KR"),
           ("GUILDS", "SDC Pres '26 · Ex-GameDev Pres '25")]
CELL, GX, GY = 15, 34, 128  # tile pitch and map origin
LOOP = 45  # seconds for one full dungeon run

TILE = ["#1a2040", "#1f4a4a", "#3b3a86", "#7a3f9e", "#a8452f"]
MOBS = ["Empty floor", "Slime", "Specter", "Treasure", "Boss"]
# 8x8 pixel sprites; each letter is a key of INK, "." is transparent.
SPRITES = {
    1: "......../......../..gggg../.gwggwg./.gkggkg./gggggggg/gggggggg/.gggggg.",
    2: "..pppp../.pppppp./.pkppkp./.pkppkp./.pppppp./.pppppp./.pppppp./.p.pp.p.",
    3: "......../.yyyyyy./ybbbbbby/ybbbbbby/yyywwyyy/ybbwwbby/ybbbbbby/yyyyyyyy",
    4: "r......r/rr.rr.rr/.rrrrrr./rrwrrwrr/rrkrrkrr/.rrrrrr./.rwrrwr./..rrrr..",
    "hero": "..yyyy../.yyyyyy./.yssssy./..skks../.cccccc./wcccccc./..cccc../..b..b..",
}
INK = {"g": "#5ff0b0", "w": "#ffffff", "k": "#10142b", "p": "#b9a8ff", "y": "#f7c948",
       "b": "#8a5a2b", "r": "#ff6b4a", "s": "#ffd9b8", "c": "#4cc9f0"}


def parse(html):
    """Return [(date, count, level)] in date order."""
    tips = {}
    for target, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)<', html):
        m = re.match(r"\s*([\d,]+) contribution", text)
        tips[target] = int(m.group(1).replace(",", "")) if m else 0
    days = []
    for td in re.findall(r"<td[^>]*data-date=[^>]*>", html):
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', td))
        days.append((dt.date.fromisoformat(attr["data-date"]),
                     tips[attr["id"]], int(attr["data-level"])))
    days.sort()
    if len(days) < 360:
        raise ValueError(f"expected about 365 days, parsed {len(days)}")
    m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if m and int(m.group(1).replace(",", "")) != sum(d[1] for d in days):
        raise ValueError("per-day counts do not add up to GitHub's own total")
    return days


def stats(days):
    counts = [c for _, c, _ in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    # Today is still in progress, so an empty today does not end the streak.
    tail = counts[:-1] if counts[-1] == 0 else counts
    current = 0
    for c in reversed(tail):
        if not c:
            break
        current += 1
    total = sum(counts)
    level = math.isqrt(total)  # level N is reached at N*N contributions
    return {"total": total, "active": sum(c > 0 for c in counts), "best": max(counts),
            "longest": longest, "current": current, "level": level,
            "floor": level ** 2, "next": (level + 1) ** 2}


def plural(n, noun):
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def text(x, y, s, size=13, fill="#c9d1f5", anchor="start", weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{s}</text>')


def symbol(name, rows):
    px = "".join(f'<rect x="{x}" y="{y}" width="1.03" height="1.03" fill="{INK[ch]}"/>'
                 for y, row in enumerate(rows.split("/")) for x, ch in enumerate(row) if ch != ".")
    return f'<symbol id="s{name}" viewBox="0 0 8 8">{px}</symbol>'


def render(user, days):
    s = stats(days)
    start = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)  # Sunday
    tiles, mobs, css, months, targets = [], [], [], [], []
    seen = None
    for date, count, level in days:
        col, row = divmod((date - start).days, 7)
        x, y = GX + col * CELL, GY + row * CELL
        tiles.append(f'<rect x="{x}" y="{y}" width="13" height="13" rx="2" fill="{TILE[level]}"/>')
        if row == 0 and date.month != seen:
            if date.day <= 7:
                months.append(text(x, GY - 8, date.strftime("%b"), 12, "#8b95c9"))
            seen = date.month
        if level:
            # Sweep down one column and up the next, so the hero never teleports.
            targets.append((col, row if col % 2 == 0 else 6 - row, x, y, level))
    targets.sort()

    path = []
    for i, (_, _, x, y, level) in enumerate(targets):
        at = 3 + 91 * i / max(len(targets) - 1, 1)  # percent of the loop
        path.append(f"{at:.2f}%{{transform:translate({x - 1}px,{y - 2}px)}}")
        css.append(f"@keyframes k{i}{{0%,{at:.2f}%{{opacity:1}}{at + .5:.2f}%,97%{{opacity:0}}100%{{opacity:1}}}}"
                   f"#m{i}{{animation:k{i} {LOOP}s linear infinite}}")
        mobs.append(f'<use id="m{i}" href="#s{level}" x="{x + 1}" y="{y + 1}" width="11" height="11"/>')
    hero = ""
    if targets:
        x0, y0, x1, y1 = *targets[0][2:4], *targets[-1][2:4]
        css.append(f"@keyframes run{{0%{{transform:translate({x0 - 1}px,{y0 - 2}px)}}{''.join(path)}"
                   f"100%{{transform:translate({x1 - 1}px,{y1 - 2}px)}}}}"
                   f"#hero{{transform:translate({x0 - 1}px,{y0 - 2}px);animation:run {LOOP}s linear infinite}}")
        hero = '<g id="hero"><use href="#shero" width="16" height="16"/></g>'

    xp = (s["total"] - s["floor"]) / (s["next"] - s["floor"])
    hud = [
        '<rect x="24" y="20" width="62" height="62" rx="10" fill="#f7c948"/>',
        text(55, 40, "LEVEL", 12, "#10142b", "middle", 700),
        text(55, 70, s["level"], 28, "#10142b", "middle", 700),
        text(102, 40, "DUNGEON OF COMMITS", 20, "#f7c948", weight=700),
        text(836, 40, f"@{user} / last 12 months", 13, "#8b95c9", "end"),
        '<rect x="102" y="54" width="734" height="12" rx="6" fill="#262d55"/>',
        f'<rect x="102" y="54" width="{max(12, 734 * xp):.0f}" height="12" rx="6" fill="#4cc9f0"/>',
        text(102, 84, f'{s["total"]} XP', 13, "#ffffff", weight=700),
        text(836, 84, f'{s["next"] - s["total"]} XP to level {s["level"] + 1} (1 contribution = 1 XP)',
             13, "#c9d1f5", "end"),
    ]

    legend, x = [], GX
    for lv, name in enumerate(MOBS):
        legend.append(f'<rect x="{x}" y="246" width="15" height="15" rx="2" fill="{TILE[lv]}"/>')
        if lv:
            legend.append(f'<use href="#s{lv}" x="{x + 1.5}" y="247.5" width="12" height="12"/>')
        legend.append(text(x + 21, 258, name, 13, "#8b95c9"))
        x += 118
    legend.append(text(836, 258, "more commits, rarer spawn", 13, "#8b95c9", "end"))

    cards = [("Current combo", plural(s["current"], "day")), ("Longest combo", plural(s["longest"], "day")),
             ("Rooms cleared", f'{s["active"]} / {len(days)}'), ("Best single day", f'{s["best"]} XP')]
    boxes = []
    for i, (label, value) in enumerate(cards):
        x = 24 + i * 206
        boxes += [f'<rect x="{x}" y="278" width="194" height="58" rx="8" fill="#1a2040"/>',
                  text(x + 14, 299, label, 13, "#8b95c9"),
                  text(x + 14, 324, value, 20, "#ffffff", weight=700)]

    quests = [("Week Warrior", "7-day combo", s["longest"], 7),
              ("Boss Slayer", "20 in one day", s["best"], 20),
              ("Room Raider", "100 active days", s["active"], 100),
              ("Legend", "1000 in a year", s["total"], 1000)]
    for i, (name, goal, have, need) in enumerate(quests):
        x, done = 24 + i * 206, have >= need
        color = "#f7c948" if done else "#8b95c9"
        boxes += [f'<rect x="{x + .75}" y="348.75" width="192.5" height="82.5" rx="8" fill="#141935" '
                  f'stroke="{color if done else "#2d3566"}" stroke-width="1.5"/>',
                  text(x + 14, 371, name, 15, color, weight=700),
                  text(x + 14, 391, goal, 13),
                  f'<rect x="{x + 14}" y="409" width="84" height="8" rx="4" fill="#262d55"/>',
                  f'<rect x="{x + 14}" y="409" width="{84 * min(have / need, 1):.0f}" height="8" rx="4" fill="{color}"/>',
                  text(x + 180, 418, "UNLOCKED" if done else f"{have}/{need}", 13, color, "end", 700)]

    label = (f'{user} contribution dungeon: level {s["level"]}, {plural(s["total"], "contribution")} in the last year, '
             f'current streak {plural(s["current"], "day")}, longest streak {plural(s["longest"], "day")}')
    return "".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        f'aria-label="{label}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">',
        "<style>", *css, "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>",
        "<defs>", *(symbol(k, v) for k, v in SPRITES.items()), "</defs>",
        f'<rect width="{W}" height="{H}" rx="14" fill="#10142b"/>',
        *hud, *months, *tiles, *mobs, hero, *legend, *boxes, "</svg>\n"])


def render_hero(user, s):
    """Player HUD in the dungeon panel's palette, fed by the same stats()."""
    xp = (s["total"] - s["floor"]) / (s["next"] - s["floor"])
    body = [
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{HERO_H - 1.5}" rx="14" fill="#10142b" '
        'stroke="#2d3566" stroke-width="1.5"/>',
        # Portrait frame with the same 8x8 hero sprite that walks the dungeon.
        '<rect x="24.75" y="24.75" width="140.5" height="140.5" rx="10" fill="#141935" '
        'stroke="#f7c948" stroke-width="1.5"/>',
        '<g id="idle"><use href="#shero" x="47" y="43" width="96" height="96"/></g>',
        text(188, 50, PLAYER, 28, "#f7c948", weight=700),
        text(836, 48, f"@{user}", 13, "#8b95c9", "end"),
        '<rect x="188" y="66" width="74" height="26" rx="6" fill="#f7c948"/>',
        text(225, 84, f'LV {s["level"]}', 15, "#10142b", "middle", 700),
        '<rect x="274" y="73" width="562" height="12" rx="6" fill="#262d55"/>',
        f'<rect x="274" y="73" width="{max(12, 562 * xp):.0f}" height="12" rx="6" fill="#4cc9f0"/>',
        text(274, 104, f'{s["total"]} XP', 13, "#ffffff", weight=700),
        text(836, 104, f'{s["next"] - s["total"]} XP to level {s["level"] + 1}', 13, "#c9d1f5", "end"),
    ]
    for i, (label, value) in enumerate(PROFILE):
        x = 188 + i * 328
        body += [f'<rect x="{x}" y="116" width="320" height="50" rx="8" fill="#1a2040"/>',
                 text(x + 14, 135, label, 12, "#8b95c9"),
                 text(x + 14, 155, escape(value), 14, "#ffffff", weight=700)]
    label = escape(f'{PLAYER}, level {s["level"]} with {s["total"]} XP. '
                   + ". ".join(f"{k.capitalize()}: {v}" for k, v in PROFILE), {'"': "&quot;"})
    return "".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {HERO_H}" width="{W}" height="{HERO_H}" '
        f'role="img" aria-label="{label}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">',
        "<style>@keyframes bob{50%{transform:translateY(-4px)}}#idle{animation:bob 1.6s steps(2) infinite}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>",
        "<defs>", symbol("hero", SPRITES["hero"]), "</defs>", *body, "</svg>\n"])


def main():
    user, out = sys.argv[1], Path(sys.argv[2])
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions",
                                 headers={"User-Agent": "contribution-dungeon"})
    with urllib.request.urlopen(req, timeout=30) as r:
        days = parse(r.read().decode("utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(user, days), encoding="utf-8")
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(render_hero(user, stats(days)), encoding="utf-8")
    print(stats(days))


if __name__ == "__main__":
    main()
