# gen_stats.py  builds assets/stats.svg and assets/graph.svg for the profile README.
# Python standard library only, so it runs on a plain GitHub Action.
#   GH_USER=FukuroCTI GITHUB_TOKEN=... python gen_stats.py
# With a token it reads exact daily counts (GraphQL); without one it reads the public calendar page.
import datetime as dt, html, json, os, re, urllib.request

USER = os.environ.get("GH_USER", "FukuroCTI")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
BG, PANEL, LINE = "#0b0f1e", "#11162a", "#262c4a"
LAV, PINK, ORANGE, DIM, WHITE = "#b8c0ee", "#e58fb0", "#f4a37a", "#6c7398", "#eef0ff"
FONT = "Consolas, 'SFMono-Regular', Menlo, 'DejaVu Sans Mono', monospace"
RAMP = " .:-=+*#%@"


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-readme-stats"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def calendar():
    """Returns [(date, count_or_level)], and whether the numbers are real counts."""
    if TOKEN:
        q = {"query": "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}",
             "variables": {"u": USER}}
        d = json.loads(get("https://api.github.com/graphql", json.dumps(q).encode()))
        weeks = d["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        return [(x["date"], x["contributionCount"]) for w in weeks for x in w["contributionDays"]], True
    page = get(f"https://github.com/users/{USER}/contributions")
    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*?data-level="(\d)"', page)
    cells += [(d_, l) for l, d_ in re.findall(r'data-level="(\d)"[^>]*?data-date="(\d{4}-\d{2}-\d{2})"', page)]
    days = sorted(set((d_, int(l)) for d_, l in cells))
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    calendar.total = int(total.group(1).replace(",", "")) if total else None
    return days, False


def streaks(days):
    vals = [v for _, v in sorted(days)]
    best = run = 0
    for v in vals:
        run = run + 1 if v > 0 else 0
        best = max(best, run)
    cur = 0
    for i, v in enumerate(reversed(vals)):
        if v > 0:
            cur += 1
        elif i == 0:
            continue                     # today can still be empty
        else:
            break
    return cur, best


def repos():
    out, page = [], 1
    while True:
        batch = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner&page={page}"))
        out += batch
        if len(batch) < 100:
            return [r for r in out if not r.get("fork") and r.get("name", "").lower() != USER.lower()]
        page += 1


def languages(rs):
    tot = {}
    for r in rs:
        for lang, n in json.loads(get(r["languages_url"])).items():
            tot[lang] = tot.get(lang, 0) + n
    s = sum(tot.values()) or 1
    return sorted(((k, v / s) for k, v in tot.items()), key=lambda x: -x[1])[:5]


def esc(s):
    return html.escape(str(s))


def night_sea(W, H):
    """A faint starfield and two rows of drifting waves behind the card."""
    import random
    rnd = random.Random(7)
    out = ['<defs><clipPath id="card"><rect x="1" y="1" width="%d" height="%d" rx="9"/></clipPath></defs>' % (W - 2, H - 2),
           '<g clip-path="url(#card)">',
           '<style>.st{animation:st 4s ease-in-out infinite} @keyframes st{0%,100%{opacity:.12}50%{opacity:.5}}'
           ' .w1{animation:w1 6s linear infinite} @keyframes w1{from{transform:translateX(0)}to{transform:translateX(-24px)}}'
           ' .w2{animation:w2 9s linear infinite} @keyframes w2{from{transform:translateX(-24px)}to{transform:translateX(0)}}</style>']
    busy = [(24, 372, 44 + i * 32 - 16, 44 + i * 32 + 6) for i in range(5)]           # stat rows
    busy += [(404, W - 24, 28, 50)] + [(404, W - 24, 76 + i * 26 - 16, 76 + i * 26 + 6) for i in range(5)]
    placed = 0
    while placed < 46:
        x, y = rnd.uniform(14, W - 14), rnd.uniform(14, H - 44)
        if any(x0 - 6 < x < x1 + 6 and y0 < y < y1 for x0, x1, y0, y1 in busy):
            continue
        placed += 1
        ch = rnd.choice(".....+*")
        out.append(f'<text x="{x:.0f}" y="{y:.0f}" fill="{LAV}" class="st" style="animation-delay:{rnd.uniform(0, 4):.2f}s;font-size:12px">{ch}</text>')
    for cls, y, col, op in (("w1", H - 22, PINK, 0.5), ("w2", H - 8, ORANGE, 0.38)):
        out.append(f'<g class="{cls}" fill="{col}" opacity="{op}">')
        out += [f'<text x="{x}" y="{y}" style="font-size:17px">~</text>' for x in range(-24, W + 48, 12)]
        out.append("</g>")
    out.append("</g>")
    return out


def stats_svg(stars, repo_n, followers, total, cur, best, langs):
    W, H = 840, 236
    rows = [("*", "stars", f"{stars:,}"), ("+", "contributions", f"{total:,}" if total is not None else "-"),
            ("~", "current streak", f"{cur} day{'s' if cur != 1 else ''}"), ("=", "best streak", f"{best} days"),
            ("o", "public repos", f"{repo_n}")]
    t = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<style>text{{font-family:{FONT};font-size:15px}} .tw{{animation:tw 3s ease-in-out infinite}} '
         f'@keyframes tw{{0%,100%{{opacity:.35}}50%{{opacity:1}}}}</style>',
         f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{BG}" stroke="{LINE}"/>']
    t += night_sea(W, H)
    for i, (sym, label, val) in enumerate(rows):
        y = 44 + i * 32
        t.append(f'<text x="32" y="{y}" fill="{ORANGE}" class="tw" style="animation-delay:{i * 0.4:.1f}s">{sym}</text>')
        t.append(f'<text x="56" y="{y}" fill="{LAV}">{esc(label)}</text>')
        t.append(f'<text x="330" y="{y}" fill="{WHITE}" text-anchor="end">{esc(val)}</text>')
    t.append(f'<line x1="380" y1="28" x2="380" y2="{H - 28}" stroke="{LINE}"/>')
    t.append(f'<text x="412" y="44" fill="{DIM}">languages</text>')
    cols = [PINK, ORANGE, LAV, "#8fd3e5", "#c9a6f2"]
    for i, (lang, frac) in enumerate(langs):
        y = 76 + i * 26
        n = max(1, round(frac * 20))
        t.append(f'<text x="412" y="{y}" fill="{LAV}">{esc(lang[:12])}</text>')
        t.append(f'<text x="540" y="{y}" fill="{cols[i]}">{"#" * n}<tspan fill="{LINE}">{"." * (20 - n)}</tspan></text>')
        t.append(f'<text x="{W - 32}" y="{y}" fill="{WHITE}" text-anchor="end">{frac * 100:.0f}%</text>')
    t.append("</svg>")
    return "\n".join(t)


def graph_svg(days, counts):
    days = sorted(days)[-371:]
    first = dt.date.fromisoformat(days[0][0])
    vals = [v for _, v in days]
    if counts:                                    # real counts -> 0..4 levels by quartile of active days
        act = sorted(v for v in vals if v > 0) or [1]
        q = [act[int(len(act) * f)] for f in (0.25, 0.5, 0.75)]
        level = lambda v: 0 if v == 0 else 1 + sum(v > x for x in q)
    else:
        level = lambda v: v
    CW, CH, X0, Y0 = 14, 16, 46, 44
    weeks = (len(days) + first.weekday() + 1) // 7 + 1
    W, H = X0 + weeks * CW + 24, Y0 + 7 * CH + 34
    chars = [".", ":", "+", "#", "@"]
    colours = [LINE, LAV, PINK, ORANGE, WHITE]
    t = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<style>text{{font-family:{FONT};font-size:13px}} .hot{{animation:hot 2.4s ease-in-out infinite}} '
         f'@keyframes hot{{0%,100%{{opacity:.55}}50%{{opacity:1}}}}</style>',
         f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="{BG}" stroke="{LINE}"/>']
    last_month = None
    for i, (d_, v) in enumerate(days):
        d = dt.date.fromisoformat(d_)
        col = (i + (first.weekday() + 1) % 7) // 7
        row = (d.weekday() + 1) % 7                # Sunday on top, like GitHub
        x, y = X0 + col * CW, Y0 + row * CH
        lv = level(v)
        cls = ' class="hot"' if lv >= 3 else ""
        delay = f' style="animation-delay:{(i * 0.37) % 2.4:.2f}s"' if lv >= 3 else ""
        t.append(f'<text x="{x}" y="{y}" fill="{colours[lv]}"{cls}{delay}>{chars[lv]}</text>')
        if d.day <= 7 and row == 0 and d.month != last_month:
            t.append(f'<text x="{x}" y="{Y0 - 18}" fill="{DIM}">{d:%b}</text>'.lower())
            last_month = d.month
    for r, name in ((1, "mon"), (3, "wed"), (5, "fri")):
        t.append(f'<text x="12" y="{Y0 + r * CH}" fill="{DIM}">{name}</text>')
    lx = W - 24 - 5 * 18 - 40 - 46
    t.append(f'<text x="{lx}" y="{H - 14}" fill="{DIM}">less</text>')
    for k in range(5):
        t.append(f'<text x="{lx + 40 + k * 18}" y="{H - 14}" fill="{colours[k]}">{chars[k]}</text>')
    t.append(f'<text x="{lx + 40 + 5 * 18 + 6}" y="{H - 14}" fill="{DIM}">more</text>')
    t.append("</svg>")
    return "\n".join(t)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    user = json.loads(get(f"https://api.github.com/users/{USER}"))
    rs = repos()
    days, counts = calendar()
    total = sum(v for _, v in days) if counts else getattr(calendar, "total", None)
    cur, best = streaks(days)
    stars = sum(r.get("stargazers_count", 0) for r in rs)
    langs = languages(rs)
    open(os.path.join(OUT, "stats.svg"), "w", encoding="utf-8").write(
        stats_svg(stars, user.get("public_repos", len(rs)), user.get("followers", 0), total, cur, best, langs))
    open(os.path.join(OUT, "graph.svg"), "w", encoding="utf-8").write(graph_svg(days, counts))
    print(f"stars {stars}  contributions {total}  streak {cur}/{best}  days {len(days)}  langs {langs}")
