"""Render a looping pixel snake over zishuQ's public GitHub activity calendar."""

import calendar
import re
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

COLORS = ("#232d3a", "#10513f", "#127f57", "#16b86c", "#42de90")


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.total = None
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h2":
            self.in_title = attrs.get("id") == "js-contribution-activity-description"
        if tag == "td" and "data-date" in attrs:
            day = date.fromisoformat(attrs["data-date"])
            level = int(attrs["data-level"])
            if day in self.days or level not in range(5):
                raise ValueError("Invalid calendar day")
            self.days[day] = level

    def handle_endtag(self, tag):
        if tag == "h2":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            match = re.search(r"([0-9,]+)\s+contributions?\s+in the last year", data)
            if match:
                self.total = int(match[1].replace(",", ""))

    def grid(self):
        if self.total is None or not 365 <= len(self.days) <= 371:
            raise ValueError("Incomplete calendar, keeping previous artwork")
        start, end = min(self.days), max(self.days)
        if (end - start).days + 1 != len(self.days):
            raise ValueError("Missing calendar days")
        sunday = start - timedelta(days=(start.weekday() + 1) % 7)
        return sunday, {divmod((d - sunday).days, 7): self.days[d] for d in sorted(self.days)}


def route(grid):
    # Alternate vertical sweeps. Adjacent weeks share a turn outside both
    # occupied intervals, so every active square is visited exactly once.
    weeks = {}
    for (x, y), level in grid.items():
        if level:
            weeks.setdefault(x, []).append(y)
    cols = sorted(weeks)
    last = max(x for x, y in grid)
    if not cols:
        return [(x, 3) for x in range(last + 1)]
    targets = [(0, min(weeks[cols[0]]))]
    for i, x in enumerate(cols):
        down = i % 2 == 0
        rows = weeks[x]
        if x - 1 not in weeks:
            targets.append((x, min(rows) if down else max(rows)))
        edge = rows + weeks.get(x + 1, [])
        targets.append((x, max(edge) if down else min(edge)))
    targets.append((last, targets[-1][1]))
    path = [targets[0]]
    for x, y in targets[1:]:
        a, b = path[-1]
        if x <= a + 1:
            if x != a:
                path.append((x, b))
            step = 1 if y > b else -1
            path.extend((x, j) for j in range(b + step, y + step, step))
        else:
            # Enter the next occupied column only at the end of the crossing.
            n = max(x - a, abs(y - b))
            for j in range(1, n):
                u = min(x - 1, max(a + 1, round(a + (x - a) * j / n)))
                path.append((u, round(b + (y - b) * j / n)))
            path.append((x, y))
    return path


def render(data, mobile=False):
    start, cells = data.grid()
    weeks = max(x for x, y in cells) + 1
    width = weeks * 20 + 32
    top = 118 if mobile else 76
    height = top + 150
    title = f"GitHub activity · {data.total:,} contributions in the last year"
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{title}</title>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#101720"/>',
        '<g font-family="Segoe UI,Arial,sans-serif" fill="#abc3dc">',
    ]

    def text(x, y, size, value, attrs=""):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" {attrs}>{value}</text>')

    y = 51 if mobile else 31
    svg.append(f'<path transform="translate(18 {y-14})" d="M0 8h5l4-10 6 20 4-10h7" stroke="#72efc4" stroke-width="3" fill="none"/>')
    text(57, y, 36 if mobile else 19, "GitHub activity", 'font-weight="bold" fill="#f1f7ff"')
    if mobile:
        text(350, y, 30, f"{data.total:,} contributions · past year")
    else:
        text(216, y, 16, f"{data.total:,} contributions in the last year")
        text(width - 207, y, 14, "Less")
        text(width - 57, y, 14, "More")
        for i, color in enumerate(COLORS):
            svg.append(f'<rect x="{width - 166 + 22*i}" y="17" width="16" height="16" rx="3" fill="{color}"/>')
    for col in range(weeks):
        day = start + timedelta(weeks=col)
        if day.day <= 7 and col < weeks - 1:
            text(16 + col * 20, top - 13, 26 if mobile else 14, calendar.month_abbr[day.month])
    svg.append('</g>')

    path = route(cells)
    hits = {point: i for i, point in enumerate(path)}
    if len(hits) != len(path) or any(level and point not in hits for point, level in cells.items()):
        raise ValueError("Invalid snake path")
    # Move off both edges to hide the wrap. The full calendar returns on every loop.
    tail = 11
    sequence = [(-i, path[0][1]) for i in range(tail + 1, 0, -1)] + path
    sequence += [(weeks + i, path[-1][1]) for i in range(tail + 2)]
    steps = len(sequence) - tail - 1
    clock = f'dur="{steps * 0.14:.2f}s" repeatCount="indefinite"'
    for (x, y), level in cells.items():
        left, up = 16 + 20*x, top + 20*y
        square = f'<rect x="{left}" y="{up}" width="16" height="16" rx="1"'
        svg.append(f'{square} fill="{COLORS[0]}"/>')
        if level:
            hit = (hits[x, y] + 1) / steps
            restore = (len(path) + 2 + tail / 2) / steps
            svg.append(f'{square} fill="{COLORS[level]}"><animate attributeName="opacity" {clock} calcMode="discrete" values="1;0;1;1" keyTimes="0;{hit:.6f};{restore:.6f};1"/></rect>')

    svg.append(f'<svg x="12" y="{top-6}" width="{width-24}" height="146" overflow="hidden">')
    for i in range(tail, -1, -1):
        points = sequence[tail-i:tail-i+steps+1]
        coords = ";".join(f"{12+20*x} {14+20*y}" for x, y in points)
        svg.append(f'<g><animateTransform attributeName="transform" type="translate" {clock} values="{coords}"/>')
        if i:
            r = 8 - i // 3
            svg.append(f'<rect x="{-r}" y="{-r}" width="{2*r}" height="{2*r}" rx="3" fill="#67ffbe" opacity="{1-0.058*i:.3f}"/>')
        else:
            angles = [0 if x != u else (90 if y < v else -90) for (x, y), (u, v) in zip(points, points[1:])]
            values = ";".join(map(str, angles))
            svg += [
                f'<g><animateTransform attributeName="transform" type="rotate" {clock} calcMode="discrete" values="{values}"/>',
                '<path fill="#ff879a" d="M8-1h7v-2h3v2h-2v2h2v2h-3V1H8z"/>',
                '<path fill="#b4ffde" d="M-8-7h3v-3H6v2h3V8H6v2H-5V7h-3z"/>',
                '<path fill="#081c29" d="M2-6h4v4H2zm0 8h4v4H2z"/></g>',
            ]
        svg.append('</g>')
    svg.append('</svg></svg>')
    return "\n".join(svg) + "\n"


if __name__ == "__main__":
    request = Request("https://github.com/users/zishuQ/contributions", headers={"Accept-Language": "en-US", "User-Agent": "zishuQ-profile"})
    data = Calendar()
    with urlopen(request, timeout=30) as response:
        data.feed(response.read().decode())
    data.close()
    for mobile in (False, True):
        out = "activity-mobile.svg" if mobile else "activity.svg"
        (Path("assets") / out).write_text(render(data, mobile))
    print(f"Rendered {len(data.days)} calendar days and {data.total} contributions")
