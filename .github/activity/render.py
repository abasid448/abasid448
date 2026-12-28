"""Draws the GitHub section of the profile README from the public contribution calendar.

Usage: python render.py <github-user> <output-dir>
Standard library only. glyphs.json holds outlines of Geist and Geist Mono (licence: OFL.txt),
because an SVG shown in a README cannot load a font.
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys
import urllib.request

CALENDAR_URL = "https://github.com/users/{user}/contributions"
PROFILE_URL = "https://api.github.com/users/{user}"
TIMEOUT_SECONDS = 30
MIN_DAYS = 300
WEEKS_WIDE, WEEKS_NARROW = 53, 27
THEMES = {
    "light": {"ink": "#0B0B0B", "text": "#26272A", "rule": "#1B1B1B", "thin": "#B9BABD", "empty": "#C9CACE", "red": "#EE4A17"},
    "dark": {"ink": "#F4F5F6", "text": "#CFD3D8", "rule": "#8B9199", "thin": "#444B54", "empty": "#444B54", "red": "#FF5C2B"},
}
GLYPHS = json.loads(pathlib.Path(__file__).with_name("glyphs.json").read_text())


def fetch(url):
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        return response.read().decode()


def parse_calendar(page):
    """Returns [(date, count)] in date order."""
    dates = {}
    for cell in re.findall(r"<td[^>]*data-date=[^>]*>", page):
        cell_id = re.search(r'\bid="([^"]+)"', cell)[1]
        dates[cell_id] = dt.date.fromisoformat(re.search(r'data-date="([^"]+)"', cell)[1])
    days = []
    for cell_id, label in re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)<', page):
        if cell_id in dates:
            count = re.match(r"([\d,]+) contribution", label.strip())
            days.append((dates[cell_id], int(count[1].replace(",", "")) if count else 0))
    if len(days) < MIN_DAYS:
        raise SystemExit(f"Read only {len(days)} days from the calendar: its markup may have changed.")
    return sorted(days)


def longest_streak(days):
    best = run = 0
    for _, count in days:
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def width(text, size, font, track=0):
    return sum((GLYPHS[font][c][0] + track) * size for c in text) - track * size


def write(text, x, y, size, font, colour, track=0):
    out = ""
    for c in text:
        advance, outline = GLYPHS[font][c]
        if outline:
            out += f'<path transform="translate({x:.1f} {y:.1f}) scale({size / 1000:.4f})" d="{outline}"/>'
        x += (advance + track) * size
    return f'<g fill="{colour}">{out}</g>'


def line_graph(weeks, x0, y0, w, h, theme):
    """Weekly totals as one line. Heights are eased so quiet weeks stay visible."""
    top = max(weeks) or 1
    points = [(x0 + i * w / (len(weeks) - 1), y0 + h - h * (v / top) ** 0.6) for i, v in enumerate(weeks)]
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        mid = (ax + bx) / 2
        d += f"C{mid:.1f} {ay:.1f} {mid:.1f} {by:.1f} {bx:.1f} {by:.1f}"
    px, py = points[weeks.index(max(weeks))]
    return (
        f'<path class="l" pathLength="1" d="{d}" fill="none" stroke="{theme["ink"]}" stroke-width="1.3"/>'
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" fill="{theme["red"]}"/>'
    )


def calendar(days, x0, y0, w, weeks, theme):
    """One dot per day, Sunday first. Returns the drawing and its bottom edge."""
    last = days[-1][0]
    start = last - dt.timedelta(days=(last.weekday() + 1) % 7 + 7 * (weeks - 1))
    step = w / weeks
    shown = [(day, count) for day, count in days if day >= start]
    peak = max(count for _, count in shown) or 1
    out, bottom = "", y0 + 7 * step + 18
    for day, count in shown:
        column, row = divmod((day - start).days, 7)
        if row == 0 and day.day <= 7 and column < weeks - 1:
            out += write(day.strftime("%b"), x0 + column * step, bottom, 11.5, "mono", theme["text"])
        radius = step * (0.14 + 0.3 * (count / peak) ** 0.5) if count else step * 0.08
        colour = theme["empty"] if not count else theme["red"] if count >= peak * 0.6 else theme["ink"]
        out += f'<circle cx="{x0 + (column + 0.5) * step:.1f}" cy="{y0 + (row + 0.5) * step:.1f}" r="{radius:.1f}" fill="{colour}"/>'
    return out, bottom


def section(days, repos, theme, narrow):
    total = f"{sum(count for _, count in days):,}"
    facts = [
        (str(sum(1 for _, count in days if count)), "active days"),
        (str(longest_streak(days)), "day best streak"),
        (str(repos), "public repos"),
    ]
    w, left, weeks = (400, 28, WEEKS_NARROW) if narrow else (900, 190, WEEKS_WIDE)
    ink, text = theme["ink"], theme["text"]
    tag_y, tag_size = (33, 13) if narrow else (40, 12.5)
    body = f'<path d="M1 {tag_y + 1}l7.7 -14" stroke="{theme["red"]}" stroke-width="1.6"/>'
    body += write("GITHUB", 28, tag_y, tag_size, "mono", text, 0.07)
    y = 104 if narrow else 72
    body += write(total, left - 3, y, 64, "bold", ink, -0.045)
    if narrow:
        body += write("contributions in the last year", left, y + 28, 16, "text", text)
        for i, (number, label) in enumerate(facts):
            x = left + i * 124
            body += write(number, x, y + 74, 24, "bold", ink, -0.03) + write(label, x, y + 94, 13, "text", text)
        y += 120
    else:
        x = left + width(total, 64, "bold", -0.045) + 12
        body += write("contributions", x, y - 21, 14.5, "text", text) + write("in the last year", x, y, 14.5, "text", text)
        for i, (number, label) in enumerate(facts):
            x = 550 + i * 126
            body += f'<path d="M{x - 16} {y - 44}V{y + 4}" stroke="{theme["thin"]}"/>'
            body += write(number, x, y - 21, 24, "bold", ink, -0.03) + write(label, x, y, 13, "text", text)
        y += 32
    totals = [sum(count for _, count in days[max(0, end - 7):end]) for end in range(len(days), 0, -7)][::-1]
    body += line_graph(totals[-weeks:], left, y, w - left - 8, 60, theme)
    grid, bottom = calendar(days, left, y + 82, w - left, weeks, theme)
    height = round(bottom + 26)
    body += grid + f'<path d="M0 {height - 2}H{w}" stroke="{theme["rule"]}" stroke-width="1.4"/>'
    label = html.escape(f"GitHub: {total} contributions in the last year, " + ", ".join(f"{n} {t}" for n, t in facts) + ".")
    css = (
        "@media (prefers-reduced-motion:no-preference){.l{stroke-dasharray:1;animation:d 2s cubic-bezier(.6,0,.2,1) backwards}}"
        "@keyframes d{from{stroke-dashoffset:1}}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {height}" role="img" aria-label="{label}">'
        f"<title>{label}</title><style>{css}</style>{body}</svg>\n"
    )


def main(user, out):
    days = parse_calendar(fetch(CALENDAR_URL.format(user=user)))
    repos = json.loads(fetch(PROFILE_URL.format(user=user)))["public_repos"]
    folder = pathlib.Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    for name, theme in THEMES.items():
        for narrow in (False, True):
            suffix = "-narrow" if narrow else ""
            (folder / f"activity{suffix}-{name}.svg").write_text(section(days, repos, theme, narrow))
    print(f"{sum(count for _, count in days):,} contributions over {len(days)} days, {repos} public repos")


if __name__ == "__main__":
    main(*sys.argv[1:3])
