"""Render a looping pixel snake over zishuQ's public GitHub activity calendar."""

import base64
import calendar
import math
import re
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen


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


# All assets are embedded. GitHub loads an SVG as an image without scripts or external resources.
def artwork(name, x, y, w, h):
    data = (Path(__file__).resolve().parents[2] / "assets" / "aurora" / (name + ".png")).read_bytes()
    encoded = base64.b64encode(data).decode()
    return (f'<image x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" '
            f'style="image-rendering:pixelated" xlink:href="data:image/png;base64,{encoded}"/>')


def label(x, y, value, size=17, color="#a5c3ed", anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-family="Consolas, DejaVu Sans Mono, monospace">{value}</text>')


def sprite_defs():
    shapes = ['''<defs>
<linearGradient id="night" x2="0" y2="1">
<stop offset="0.3" stop-color="#09132f"/><stop offset="1" stop-color="#101b39"/>
</linearGradient>
<linearGradient id="beam"><stop stop-color="#ffe690" stop-opacity="0"/><stop offset="1" stop-color="#fff6ab"/></linearGradient>
<linearGradient id="charge"><stop stop-color="#856bff"/><stop offset=".54" stop-color="#46cbff"/><stop offset="1" stop-color="#65ffcf"/></linearGradient>
<radialGradient id="halo"><stop stop-color="#4cf7ef" stop-opacity=".7"/><stop offset="1" stop-color="#2edafa" stop-opacity="0"/></radialGradient>
<radialGradient id="sun"><stop stop-color="#ffdc64" stop-opacity=".9"/><stop offset="1" stop-color="#ff9418" stop-opacity="0"/></radialGradient>
<path id="glint" d="M-1-7H1V-3H3V-1H7V1H3V3H1V7H-1V3H-3V1H-7V-1H-3V-3H-1Z"/>
<g id="burst"><use xlink:href="#glint" x="-11" y="-12" fill="#fff8c4"/><use xlink:href="#glint" x="12" y="-7" fill="#72ffe5"/>
<path fill="#ffe99f" d="M-14 6h3v3h-3zm18 6h4v4H4zm-1-31h3v3H3z"/></g>
<g id="tile"><rect x="-8" y="-8" width="16" height="16" rx="2" fill="#1c3052"/>
<path d="M-6-7H6" stroke="#2b4166"/><path d="M-6 7H6" stroke="#14233f"/></g>
<g id="face">
<path fill="#ff8194" d="M10-1h9v-3h4v2h-2v4h2v2h-4V1h-9z"><animateTransform attributeName="transform" type="scale" values="1 1;.6 1;1 1;1 1" keyTimes="0;.14;.26;1" dur="1.1s" repeatCount="indefinite"/></path>
<path fill="#07132b" d="M-12-9h4v-5H6v3h6v4h3V7h-3v4H6v3H-8V9h-4z"/>
<path fill="#1f9bb5" d="M-11-7h4v-5H5v3h6v4h2V5h-2v4H5v3H-7V7h-4z"/>
<path fill="#7dffdc" d="M-8-7h3v-4H5v2h5v4h2V5h-2v4H5v2H-5V7h-3z"/>
<path fill="#dcfff2" d="M5-8h4v4h3v8H9v4H5zM-6-7h4v-3h6v2H0v2h-6z"/>
<path fill="#ffba53" stroke="#402556" stroke-width="1.2" d="M-5-7l-9-8 3 8 6 4zM-5 7l-9 8 3-8 6-4z"/>
<path fill="#fff3aa" d="M-7-7l-6-6 3 6zM-7 7l-6 6 3-6z"/>
<path fill="#051c39" d="M1-9h5v5H1zM1 4h5v5H1zM9-3h2v2H9zm0 4h2v2H9z"/>
<path fill="#fff" d="M3-8h2v2H3zM3 5h2v2H3z"/>
<path fill="#ff8894" d="M-3-9h3v3h-3zM-3 6h3v3h-3z"/>
<path fill="#107a99" d="M-7 0l4-4 4 4-4 4z"/><path fill="#fff898" d="M-5 0l2-2 2 2-2 2z"/>
</g>''']
    # Blue to gold, in the same order as GitHub's four nonzero levels.
    for n, (bottom, face, light) in enumerate([
        ("#105a80", "#219fb2", "#65e3dc"), ("#087f87", "#29dbab", "#a8ffdf"),
        ("#7040d1", "#ae7fff", "#f5cfff"), ("#df7139", "#ffb342", "#fff9b0"),
    ], 1):
        shapes.append(f'''<g id="gem{n}">
<rect x="-8" y="-8" width="16" height="16" rx="3" fill="{bottom}"/>
<path fill="{face}" d="M-7-5h2v-2H5v2h2v8H5v2H-5V3h-2z"/>
<path fill="{light}" d="M-5-5h10v2H-5zm-1 2h3v3h-3z"/>
<path fill="{bottom}" d="M-3 1h6L0 5z"/>
</g>''')
    shapes.append("</defs>")
    return "\n".join(shapes)


def panorama(width, total, mobile):
    suffix = "-mobile" if mobile else ""
    light = width - (68 if mobile else 128)
    dragon = 270 if mobile else 478
    parts = [
        artwork("sky" + suffix, 0, 0, width, 172),
        f'<g transform="translate({light} 40)"><path d="M-2 -2L-210 -19V20L-2 2Z" fill="url(#beam)">'
        '<animate attributeName="opacity" values=".12;.75;.12;.12" keyTimes="0;.28;.56;1" dur="5s" repeatCount="indefinite"/>'
        '<animateTransform attributeName="transform" type="rotate" values="-7;4;-7" dur="10s" repeatCount="indefinite"/></path></g>',
        f'<g transform="translate({dragon} {46 if mobile else 30})"><g>',
        '<animateTransform attributeName="transform" type="translate" values="0 0;0 -4;0 0;0 3;0 0" dur="3.4s" repeatCount="indefinite"/>',
        artwork("serpent", 0, 0, 216 if mobile else 308, 86 if mobile else 122),
        '</g></g>',
        artwork("title" + suffix, 24 if mobile else 32, 22, 263 if mobile else 330, 78),
    ]
    if mobile:
        parts.append(label(26, 113, f"{total:,} contributions", 21, "#edfaff"))
        parts.append(label(26, 138, "in the last year", 17))
    else:
        parts.append(label(34, 124, f"{total:,} contributions in the last year", 19, "#e0eaff"))
    for i, x in enumerate([16, dragon - 14, dragon + 67, width - 26, light - 72]):
        parts.append(f'<use xlink:href="#glint" x="{x}" y="{[48,35,18,67,97][i]}" fill="#adffff">'
                     f'<animate attributeName="opacity" values=".2;1;.2" dur="{2+i*.47:.2f}s" repeatCount="indefinite"/></use>')
    parts.append(f'<g transform="translate({width-200} 0)"><g>'
                 '<animateTransform attributeName="transform" type="translate" values="40 -8;-113 52;-113 52" keyTimes="0;.19;1" dur="6s" repeatCount="indefinite"/>'
                 '<animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.085;.19;1" dur="6s" repeatCount="indefinite"/>'
                 '<path d="M0 0L55 -23 3 2Z" fill="#aaffff"/><circle r="3" fill="#fff"/></g></g>')
    return parts


def animation(values, times, attr, clock, mode="linear"):
    return (f'<animate attributeName="{attr}" {clock} calcMode="{mode}" values="{values}" '
            f'keyTimes="{";".join(f"{t:.6f}" for t in times)}"/>')


def racer(path, span, tail, clock):
    # Draw the same timeline through two windows on narrow screens.
    sequence = [(-i, path[0][1]) for i in range(tail+1, 0, -1)] + path
    sequence.extend((path[-1][0]+i+1, path[-1][1]) for i in range(span - len(path)))
    parts = ['<g id="racer">']
    palette = ["#c1fff2", "#82ffe0", "#4cfada", "#21e8d8", "#28d9f8", "#32c0ff",
               "#56a3ff", "#7179ff", "#956bff", "#a35afa", "#a241fc", "#753ce7", "#6137b6"]
    for i in range(tail, -1, -1):
        points = sequence[tail-i:tail-i+span+1]
        coords = ";".join(f"{x*20} {y*20}" for x, y in points)
        parts.append(f'<g><animateTransform attributeName="transform" type="translate" {clock} values="{coords}"/>')
        if i:
            r = 10 - i//2
            parts.append(f'<circle r="{r*2.1}" fill="url(#halo)" opacity="{(tail+1-i)/tail:.2f}"/>'
                         f'<rect x="{-r}" y="{-r}" width="{2*r}" height="{2*r}" rx="{min(r,4)}" fill="{palette[i]}" stroke="#152052" stroke-width="1.2"/>'
                         f'<path d="M{-r+3} {-r+3}h{2*r-6}" stroke="white" stroke-opacity=".6" stroke-width="2"/>')
            if i <= 7:
                parts.append('<path d="M-3 1l3-3 3 3-3 3z" fill="#142c86" opacity=".45"/>')
        else:
            angles = [round(math.degrees(math.atan2(v-y,u-x))) for (x,y),(u,v) in zip(points, points[1:])]
            parts.append('<circle r="31" fill="url(#halo)"/>'
                         f'<g><animateTransform attributeName="transform" type="rotate" {clock} calcMode="discrete" values="{";".join(map(str,angles))}"/>'
                         '<use xlink:href="#face" transform="scale(1.13)"/></g>')
        parts.append('</g>')
    parts.append('</g>')
    return parts


def hud(width, y, times, clock, mobile):
    n = len(times)
    left = 222 if mobile else 231
    length = width - left - (246 if mobile else 276)
    parts = [f'<path d="M28 {y-29}H{width-28}" stroke="#29385f"/>',
             f'<g transform="translate(44 {y}) scale(1.4)"><use xlink:href="#gem4"/></g>',
             label(110, y+6, f"/ {n} DAYS", 16 if mobile else 18, "#bbd3f8")]
    stops = [0, *times, 1]
    counts = [*range(n+1), n]
    # A clipped strip of numbers follows exactly the same hit times as the gems.
    parts.append('<clipPath id="digits"><rect width="60" height="30"/></clipPath>')
    parts.append(f'<g transform="translate(61 {y-15})" clip-path="url(#digits)"><g>')
    values = ";".join(f"0 {-k*30}" for k in counts)
    keys = ";".join(f"{t:.6f}" for t in stops)
    parts.append(f'<animateTransform attributeName="transform" type="translate" {clock} calcMode="discrete" values="{values}" keyTimes="{keys}"/>')
    parts.extend(label(42, 22+k*30, f"{k:02}", 22, "#ffe4a1", "end") for k in range(n+1))
    parts.append('</g></g>')
    parts.append(f'<rect x="{left}" y="{y-6}" width="{length}" height="12" rx="3" fill="#26365f"/>')
    progress = ";".join(str(round(k*length/max(n,1))) for k in counts)
    parts.append(f'<rect x="{left}" y="{y-6}" width="0" height="12" rx="3" fill="url(#charge)">'
                 + animation(progress, stops, "width", clock, "discrete") + '</rect>')
    for u in range(left+16, left+length, 16):
        parts.append(f'<path d="M{u} {y-6}v12" stroke="#0c1836" stroke-width="2"/>')
    parts.append(label(width-225, y+6, "Less", 16))
    for i in range(5):
        parts.append(f'<use xlink:href="#{"gem"+str(i) if i else "tile"}" x="{width-172+22*i}" y="{y}"/>')
    parts.append(label(width-68, y+6, "More", 16))
    return parts


def render(data, mobile=False):
    start, cells = data.grid()
    weeks = max(x for x, y in cells) + 1
    columns = (weeks+1)//2 if mobile else weeks
    width = 600 if mobile else 1120
    height = 621 if mobile else 417
    top = 215
    rows = 2 if mobile else 1
    first = (width - columns * 20)//2 + 10
    # Two spare positions between rows let the head leave one edge and enter the other.
    course = []
    for row in range(rows):
        grid = {(x % columns, y): level for (x, y), level in cells.items() if x//columns == row}
        if row:
            course.extend([(columns, course[-1][1]), (columns+1, 0)])
        course.extend((x + row*(columns+2), y) for x, y in route(grid))
    hits = {p: i+1 for i, p in enumerate(course)}
    if len(hits) != len(course):
        raise ValueError("Repeated snake path")
    tail = 12
    span = len(course) + tail + 16
    clock = f'dur="{span * .122:.3f}s" repeatCount="indefinite"'
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>Aurora Run · {data.total:,} contributions in the last year</title>',
        sprite_defs(),
        '<defs>', *racer(course, span, tail, clock), '</defs>',
        f'<clipPath id="frame"><rect width="{width}" height="{height}" rx="16"/></clipPath>',
        '<g clip-path="url(#frame)">',
        f'<rect width="{width}" height="{height}" fill="url(#night)"/>',
        *panorama(width, data.total, mobile),
    ]
    times = []
    sparks = []
    for row in range(rows):
        base = top + 204*row
        last = min(columns, weeks - row*columns)
        for col in range(last):
            day = start + timedelta(weeks=(row*columns+col))
            if day.day <= 7 and col < last - 1:
                parts.append(label(first+col*20-8, base-22, calendar.month_abbr[day.month],
                                   18 if mobile else 16))
        for (week, day), level in cells.items():
            if week//columns != row:
                continue
            col = week % columns
            x, y = first+col*20, base+day*20
            parts.append(f'<use xlink:href="#tile" x="{x}" y="{y}"/>')
            if not level:
                continue
            t = hits[col+row*(columns+2), day]/span
            times.append(t)
            # Restore gems in a wave, after the tail passes the last active day.
            reset = (span-13+week*9/weeks)/span
            parts.append(f'<g transform="translate({x} {y})">' +
                         animation("1;1;.18;.18;1;1", [0,t,t+1/span,reset,reset+3/span,1], "opacity", clock))
            if level >= 3:
                parts.append(f'<circle r="18" fill="url(#{"sun" if level==4 else "halo"})" opacity=".65"/>')
            parts.append(f'<use xlink:href="#gem{level}"/></g>')
            fade = [0,t,t+1/span,t+4/span,1]
            keys = ";".join(f"{v:.6f}" for v in fade)
            sparks.append(f'<g transform="translate({x} {y})" opacity="0">'
                          + animation("0;0;1;0;0", fade, "opacity", clock)
                          + f'<g><animateTransform attributeName="transform" type="scale" {clock} values="0;0;.85;1.65;1.65" keyTimes="{keys}"/>'
                          '<use xlink:href="#burst"/></g></g>')
        parts.append(f'<svg x="{first-14}" y="{base-21}" width="{last*20+8}" height="162" overflow="hidden">'
                     f'<use xlink:href="#racer" x="{14-row*(columns+2)*20}" y="21"/></svg>')
    parts.extend(sparks)
    parts.extend(hud(width, height-34, sorted(times), clock, mobile))
    parts.extend(['</g>', f'<rect x=".75" y=".75" width="{width-1.5}" height="{height-1.5}" rx="16" fill="none" stroke="#293d69" stroke-width="1.5"/>','</svg>'])
    return "\n".join(parts) + "\n"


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
