"""Render an animation from the same public contribution calendar shown by GitHub."""
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from time import sleep
from urllib.error import URLError
from urllib.request import Request, urlopen
import json
import re
import sys

STEP = 14
PAD = 14
DURATION = 18
PALETTE = ("#243137", "#385752", "#548779", "#83b39d", "#cce4d0")


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.levels = {}

    def handle_starttag(self, tag, attributes):
        if tag != "td":
            return
        cell = dict(attributes)
        if "data-date" in cell and cell.get("data-level") in {"0", "1", "2", "3", "4"}:
            self.levels[date.fromisoformat(cell["data-date"])] = int(cell["data-level"])


def read_calendar(login):
    if not re.fullmatch(r"[A-Za-z0-9-]+", login):
        raise ValueError("Expected a GitHub login")
    request = Request(
        f"https://github.com/users/{login}/contributions",
        headers={"User-Agent": "GitHub profile contribution art", "Accept": "text/html"},
    )
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                parser = Calendar()
                parser.feed(response.read().decode("utf-8"))
            break
        except (OSError, URLError):
            if attempt == 2:
                raise
            sleep(2 ** attempt)
    levels = parser.levels
    if len(levels) < 360 or (max(levels) - min(levels)).days > 385:
        raise ValueError("GitHub returned an incomplete contribution calendar")
    return levels


def render(levels, animated):
    last = max(levels)
    first = last - timedelta(days=364)
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    weeks = (last - sunday).days // 7 + 1
    width = (weeks + 2) * STEP + PAD * 2
    height = 7 * STEP + PAD * 2
    path = [(-1, 0)]
    for week in range(weeks):
        rows = range(7) if week % 2 == 0 else range(6, -1, -1)
        path.extend((week, row) for row in rows)
    path.append((weeks, path[-1][1]))
    ranks = {cell: index for index, cell in enumerate(path)}

    def point(week, row):
        return PAD + (week + 1) * STEP, PAD + row * STEP

    cells = []
    for day, level in sorted(levels.items()):
        if day < first:
            continue
        week, row = divmod((day - sunday).days, 7)
        x, y = point(week, row)
        delay = DURATION * ranks[(week, row)] / (len(path) - 1)
        effect = f' class="food" style="--when:{delay:.3f}s"' if animated and level else ""
        cells.append(f'<rect x="{x}" y="{y}" width="11" height="11" rx="2" fill="{PALETTE[level]}"{effect}/>')
    animation = ""
    snake = ""
    if animated:
        moves = []
        for index, cell in enumerate(path):
            x, y = point(*cell)
            percent = 100 * index / (len(path) - 1)
            moves.append(f"{percent:.4f}%{{transform:translate({x}px,{y}px)}}")
        animation = (
            "<style>"
            f".snake{{animation:slither {DURATION}s linear var(--wait) both}}"
            f".food{{animation:eaten .22s ease var(--when) forwards, restore .55s ease {DURATION + .35}s forwards}}"
            f"@keyframes slither{{{''.join(moves)}}}"
            "@keyframes eaten{to{opacity:.16}} @keyframes restore{to{opacity:1}}"
            "@media(prefers-reduced-motion:reduce){.food,.snake{animation:none}.snake{display:none}}"
            "</style>"
        )
        parts = [(.19, 7, "#8c6b47"), (.12, 8, "#b28a55"), (.06, 9, "#d4ac72"), (0, 11, "#f2d6a0")]
        snake = "".join(
            f'<rect class="snake" style="--wait:{delay}s" x="{(11-size)/2}" y="{(11-size)/2}" '
            f'width="{size}" height="{size}" rx="3" fill="{color}"/>'
            for delay, size, color in parts
        )
    title = "Snake animation of Shuyang Xing’s GitHub contribution calendar" if animated else "Shuyang Xing’s GitHub contribution calendar"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">\n'
        f'<title id="title">{title}</title>\n{animation}\n'
        f'<rect width="{width}" height="{height}" rx="11" fill="#10191e"/>\n'
        + "\n".join(cells) + "\n" + snake + "\n</svg>\n"
    )


def main():
    levels = read_calendar(sys.argv[1])
    output = Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=True)
    for animated, filename in [(True, "contributions-snake.svg"), (False, "contributions-static.svg")]:
        (output / filename).write_text(render(levels, animated), encoding="utf-8")
    print(json.dumps({"days": len(levels), "last_day": str(max(levels)), "active_days": sum(v > 0 for v in levels.values())}))


if __name__ == "__main__":
    main()
