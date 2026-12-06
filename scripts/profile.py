"""Build self-hosted profile instruments from public GitHub data."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
import json
import math
import os
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw
from wormsign import ASSETS, USER, face, read_calendar

ROOT = ASSETS.parent
BG, PANEL, LINE = "#10131e", "#191d2b", "#363a4a"
CREAM, GOLD, MUTED, BLUE = "#fff1d8", "#ffc781", "#a4aabc", "#81cfda"


def api(path):
    headers = {"User-Agent": f"{USER}-profile", "Accept": "application/vnd.github+json"}
    if os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GH_TOKEN']}"
    with urlopen(Request(f"https://api.github.com/{path}", headers=headers), timeout=35) as response:
        return json.load(response)


def collect():
    user = api(f"users/{USER}")
    repos = []
    page = 1
    while True:
        batch = api(f"users/{USER}/repos?per_page=100&sort=updated&page={page}")
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    days, total = read_calendar()
    return {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "followers": user["followers"],
        "contributions": total,
        "days": {day.isoformat(): level for day, level in sorted(days.items())},
        "repos": [{key: repo[key] for key in (
            "name", "html_url", "description", "language", "stargazers_count",
            "forks_count", "fork", "archived", "pushed_at"
        )} for repo in repos],
    }


def metrics(data):
    days = {date.fromisoformat(day): level for day, level in data["days"].items()}
    active = sum(level > 0 for level in days.values())
    streak = longest = 0
    previous = None
    weekdays = Counter()
    for day, level in sorted(days.items()):
        streak = (streak + 1 if previous == day - timedelta(days=1) else 1) if level else 0
        longest = max(longest, streak)
        previous = day
        if level:
            weekdays[day.weekday()] += 1
    last = max(days)
    weeks = [sum(days.get(last - timedelta(days=offset), 0) > 0
                 for offset in range(week * 7, week * 7 + 7)) for week in reversed(range(12))]
    repos = [repo for repo in data["repos"] if not repo["fork"]]
    languages = Counter(repo["language"] for repo in repos if repo["language"])
    busiest = " / ".join(("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")[day]
                         for day, count in sorted(weekdays.items()) if count == max(weekdays.values())) if weekdays else "NO ACTIVITY"
    return {"active": active, "longest": longest, "weeks": weeks, "languages": languages,
            "stars": sum(repo["stargazers_count"] for repo in repos), "busiest": busiest,
            "window": f"{min(days):%d %b %Y} — {last:%d %b %Y}"}


def canvas(height):
    image = Image.new("RGB", (2120, height * 2), BG)
    return image, ImageDraw.Draw(image)


def text(draw, xy, value, size=14, color=CREAM, style="mono", anchor=None):
    draw.text(tuple(round(v * 2) for v in xy), str(value), font=face(size * 2, style), fill=color, anchor=anchor)


def line(draw, points, color=LINE, width=1):
    draw.line([(round(x * 2), round(y * 2)) for x, y in points], fill=color, width=width * 2)


def box(draw, bounds, fill=PANEL, outline=LINE, radius=10):
    draw.rounded_rectangle(tuple(round(v * 2) for v in bounds), radius=radius * 2, fill=fill, outline=outline, width=2)


def save(image, name):
    image.resize((1060, image.height // 2), Image.Resampling.LANCZOS).save(ASSETS / name, optimize=True)


def dashboard(data):
    stats = metrics(data)
    image, draw = canvas(662)
    text(draw, (32, 26), "02 / THE OBSERVATORY", 13, GOLD)
    text(draw, (32, 54), "Signals from the desert", 34, style="title")
    text(draw, (1028, 34), "PUBLIC GITHUB TELEMETRY", 12, BLUE, anchor="ra")
    text(draw, (1028, 91), data["updated"], 11, MUTED, anchor="ra")
    for i, (number, label, detail) in enumerate([
        (f"{data['contributions']:,}", "CONTRIBUTIONS", "GitHub's last-year total"),
        (stats["active"], "ACTIVE DAYS", "Days with contributions"),
        (stats["longest"], "LONGEST RUN", "Consecutive active days"),
        (len(data["repos"]), "PUBLIC REPOSITORIES", "All public repositories"),
    ]):
        x = 32 + i * 253
        box(draw, (x, 119, x + 237, 245))
        text(draw, (x + 16, 132), f"{i + 1:02d} / {label}", 11, GOLD)
        text(draw, (x + 16, 153), number, 43, style="title")
        text(draw, (x + 16, 219), detail, 10, MUTED)
    box(draw, (32, 263, 663, 468))
    text(draw, (50, 280), "ACTIVITY PULSE", 14, BLUE)
    text(draw, (644, 283), "12 WEEKS / ACTIVE DAYS", 10, MUTED, anchor="ra")
    for tick in (0, 3, 7):
        y = 430 - tick * 15
        line(draw, [(76, y), (641, y)])
        text(draw, (60, y), tick, 10, MUTED, anchor="rm")
    for index, count in enumerate(stats["weeks"]):
        x = 84 + index * 46
        box(draw, (x, 430 - max(2, count * 15), x + 26, 430), GOLD if index == 11 else "#8b624b", outline=None, radius=3)
    text(draw, (76, 443), "12 WEEKS AGO", 9, MUTED)
    text(draw, (640, 443), "LATEST 7 DAYS", 9, GOLD, anchor="ra")
    box(draw, (681, 263, 1028, 468))
    text(draw, (701, 280), "LANGUAGE SIGNATURE", 14, BLUE)
    text(draw, (701, 307), "Primary language / own repositories", 10, MUTED)
    languages = stats["languages"].most_common(3)
    for index, (language, count) in enumerate(languages):
        y = 335 + index * 40
        text(draw, (701, y), language[:24], 12)
        text(draw, (1007, y), f"{count} REPO{'S' if count != 1 else ''}", 10, GOLD, anchor="ra")
        box(draw, (701, y + 21, 1007, y + 25), LINE, outline=None, radius=1)
        box(draw, (701, y + 21, 701 + 306 * count / sum(stats["languages"].values()), y + 25), BLUE, outline=None, radius=1)
    if not languages:
        text(draw, (701, 351), "Awaiting language data", 12, MUTED)
    text(draw, (32, 493), "FIELD NOTES", 12, GOLD)
    text(draw, (32, 520), f"{data['followers']} FOLLOWERS   /   {stats['stars']} STARS ON OWN REPOS", 14)
    text(draw, (32, 551), f"MOST ACTIVE WEEKDAY: {stats['busiest']}", 13, BLUE)
    line(draw, [(32, 590), (1028, 590)])
    text(draw, (32, 607), stats["window"].upper(), 11, MUTED)
    text(draw, (1028, 607), "SOURCE / GITHUB PUBLIC API + CONTRIBUTION CALENDAR", 10, MUTED, anchor="ra")
    text(draw, (32, 632), "Weekday = most active dates (ties shown). Language = repository count, not proficiency.", 10, MUTED)
    save(image, "observatory.png")


def flightplan():
    image, draw = canvas(420)
    for i in range(110):
        x, y = (i * 197 + 17) % 1060, (i * 83 + 29) % 420
        draw.ellipse((x * 2, y * 2, x * 2 + 2, y * 2 + 2), fill="#42485d")
    text(draw, (32, 25), "01 / FLIGHT PLAN", 13, GOLD)
    text(draw, (32, 51), "A few worlds in one orbit.", 31, style="title")
    cx, cy = 520, 247
    for radius in (65, 105, 149):
        points = [(cx + radius * math.cos(t * math.pi / 90), cy + radius * .64 * math.sin(t * math.pi / 90)) for t in range(181)]
        line(draw, points, "#3d4356")
    for a in range(0, 360, 10):
        rad = math.radians(a)
        line(draw, [(cx + 164 * math.cos(rad), cy + 109 * math.sin(rad)), (cx + 168 * math.cos(rad), cy + 112 * math.sin(rad))], GOLD if a % 30 == 0 else LINE)
    draw.ellipse((958, 412, 1122, 576), fill="#bd7952", outline=GOLD, width=3)
    for offset in range(-26, 36, 8):
        points = [(cx + x, cy + offset + 6 * math.sin(x / 20 + offset)) for x in range(-32, 33)]
        line(draw, points, "#e3ad76", 2)
    text(draw, (520, 377), "ARRAKIS / CURIOSITY HAS NO SINGLE ORBIT", 10, GOLD, anchor="mm")
    for x, y, number, title, desc, target in [
        (32, 132, "01", "AEROSPACE", "Figuring out how things fly.", (433, 196)),
        (745, 132, "02", "PYTHON", "Turning questions into code.", (608, 194)),
        (32, 294, "03", "JAPANESE", "One more word. One more world.", (427, 294)),
        (745, 294, "04", "DUNE", "Politics, power, and sandworms.", (619, 294)),
    ]:
        text(draw, (x, y), f"{number} / {title}", 17, GOLD if number in ("01", "04") else BLUE)
        text(draw, (x, y + 31), desc, 12, MUTED)
        start = (x + 270, y + 20) if x < 500 else (x - 16, y + 20)
        line(draw, [start, ((start[0] + target[0]) / 2, start[1]), target], "#646176")
        tx, ty = target
        draw.ellipse(((tx - 4) * 2, (ty - 4) * 2, (tx + 4) * 2, (ty + 4) * 2), fill=BLUE)
    save(image, "flightplan.png")


def project_section(data):
    cards = []
    known = {
        USER: ("The Arrakis profile", "An animated desert, a contribution-eating sandworm, and public GitHub telemetry. Python draws the artwork; GitHub Actions keeps it moving."),
        f"{USER}.github.io": ("My corner of the internet", "The source behind my personal website. A place for the things I make and the things I’m curious about."),
    }
    for repo in data["repos"]:
        if repo["fork"] or repo["archived"]:
            continue
        title, description = known.get(repo["name"], (repo["name"], repo["description"] or "Explore the source and recent work."))
        cards.append(f'<tr><td width="30%"><a href="{escape(repo["html_url"], quote=True)}"><strong>{escape(title)}</strong></a></td>'
                     f'<td>{escape(description)}<br><br><code>{escape(repo["language"] or "Mixed")}</code> · '
                     f'{repo["stargazers_count"]} stars · {repo["forks_count"]} forks · pushed {escape(repo["pushed_at"][:10])}</td></tr>')
        if len(cards) == 4:
            break
    return '<table>\n' + '\n'.join(cards) + '\n</table>' if cards else 'New transmissions are on their way.'


def update_readme(data):
    path = ROOT / "README.md"
    content = path.read_text(encoding="utf-8")
    start, end = "<!-- PROJECTS:START -->", "<!-- PROJECTS:END -->"
    before, remainder = content.split(start, 1)
    _, after = remainder.split(end, 1)
    path.write_text(before + start + '\n' + project_section(data) + '\n' + end + after, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="Render a saved snapshot without network requests")
    args = parser.parse_args()
    data = json.loads(args.snapshot.read_text(encoding="utf-8")) if args.snapshot else collect()
    dashboard(data)
    flightplan()
    update_readme(data)
    (ASSETS / "profile-data.json").write_text(json.dumps(data, indent=2) + '\n', encoding="utf-8")


if __name__ == "__main__":
    main()
