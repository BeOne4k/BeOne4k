
import os
import json
import math
import urllib.request
from datetime import datetime, date
from zoneinfo import ZoneInfo
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "quyxdev")
TOKEN = os.environ["GH_TOKEN"]

TIMEZONE = ZoneInfo("Asia/Tbilisi")
NOW = datetime.now(TIMEZONE)
TODAY = NOW.date()


def first_day_of_month(year: int, month: int) -> date:
    return date(year, month, 1)


def add_months(year: int, month: int, delta: int):
    total = year * 12 + (month - 1) + delta
    new_year = total // 12
    new_month = total % 12 + 1
    return new_year, new_month


# Last 12 months including current month

start_year, start_month = add_months(
    TODAY.year, TODAY.month, -11
)

START_DATE = first_day_of_month(start_year, start_month)

QUERY = """
query($username: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $username) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

payload = {
    "query": QUERY,
    "variables": {
        "username": USERNAME,
        "from": f"{START_DATE}T00:00:00+04:00",
        "to": NOW.isoformat()
    }
}

request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps(payload).encode(),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "QUYX-Activity-Graph"
    }
)

with urllib.request.urlopen(request) as response:
    result = json.load(response)

if result.get("errors"):
    raise RuntimeError(result["errors"])

calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]

days = [
    day
    for week in calendar["weeks"]
    for day in week["contributionDays"]
]

# Build month list

months = []

for i in range(12):
    y, m = add_months(start_year, start_month, i)
    months.append((y, m))

# Aggregate contributions by month

monthly_totals = {
    (y, m): 0 for (y, m) in months
}

for day in days:
    d = date.fromisoformat(day["date"])
    key = (d.year, d.month)

    if key in monthly_totals:
        monthly_totals[key] += day["contributionCount"]

values = [
    monthly_totals[(y, m)]
    for (y, m) in months
]

labels = [
    date(y, m, 1).strftime("%b")
    for y, m in months
]

# Calculate Y-axis scale

max_value = max(values) if values else 0

if max_value <= 5:
    step_value = 1
elif max_value <= 20:
    step_value = 5
elif max_value <= 50:
    step_value = 10
elif max_value <= 100:
    step_value = 20
else:
    step_value = 25

y_max = max(
    step_value * math.ceil(max_value / step_value),
    step_value * 5
)

# SVG layout

WIDTH = 900
HEIGHT = 270

LEFT = 60
RIGHT = 20
TOP = 15
BOTTOM = 55

CHART_WIDTH = WIDTH - LEFT - RIGHT
CHART_HEIGHT = HEIGHT - TOP - BOTTOM

# Purple color palette

GRID_COLOR = "#262235"
AXIS_TEXT = "#A78BFA"
LINE_COLOR = "#A855F7"
POINT_COLOR = "#C084FC"
FILL_TOP = "#7C3AED"
FILL_BOTTOM = "#7C3AED"


def x_pos(index: int) -> float:
    if len(values) == 1:
        return LEFT + CHART_WIDTH / 2

    return LEFT + (
        CHART_WIDTH * index / (len(values) - 1)
    )


def y_pos(value: int) -> float:
    if y_max == 0:
        return TOP + CHART_HEIGHT

    return TOP + CHART_HEIGHT - (
        value / y_max
    ) * CHART_HEIGHT


points = [
    (x_pos(i), y_pos(v))
    for i, v in enumerate(values)
]

polyline_points = " ".join(
    f"{x:.2f},{y:.2f}"
    for x, y in points
)

# Gradient area under the graph

area_path = []

if points:
    area_path.append(
        f"M {points[0][0]:.2f} "
        f"{TOP + CHART_HEIGHT:.2f}"
    )

    area_path.append(
        f"L {points[0][0]:.2f} "
        f"{points[0][1]:.2f}"
    )

    for x, y in points[1:]:
        area_path.append(f"L {x:.2f} {y:.2f}")

    area_path.append(
        f"L {points[-1][0]:.2f} "
        f"{TOP + CHART_HEIGHT:.2f}"
    )

    area_path.append("Z")

# Create SVG

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" '
    f'width="{WIDTH}" height="{HEIGHT}" '
    f'viewBox="0 0 {WIDTH} {HEIGHT}">',

    "<defs>",

    '<linearGradient id="activityFill" '
    'x1="0" y1="0" x2="0" y2="1">',

    f'<stop offset="0%" '
    f'stop-color="{FILL_TOP}" '
    f'stop-opacity="0.35"/>',

    f'<stop offset="100%" '
    f'stop-color="{FILL_BOTTOM}" '
    f'stop-opacity="0.02"/>',

    "</linearGradient>",
    "</defs>",

    '<g font-family="Arial, sans-serif">'
]

# Horizontal grid and Y-axis labels

for tick in range(0, y_max + 1, step_value):
    y = y_pos(tick)

    svg.append(
        f'<line x1="{LEFT}" y1="{y:.2f}" '
        f'x2="{WIDTH - RIGHT}" y2="{y:.2f}" '
        f'stroke="{GRID_COLOR}" '
        f'stroke-dasharray="3 3"/>'
    )

    svg.append(
        f'<text x="{LEFT - 10}" y="{y + 4:.2f}" '
        f'text-anchor="end" font-size="10" '
        f'fill="{AXIS_TEXT}">{tick}</text>'
    )

# Vertical grid and month labels

for i, label in enumerate(labels):
    x = x_pos(i)

    svg.append(
        f'<line x1="{x:.2f}" y1="{TOP}" '
        f'x2="{x:.2f}" y2="{TOP + CHART_HEIGHT}" '
        f'stroke="{GRID_COLOR}" '
        f'stroke-dasharray="3 3"/>'
    )

    svg.append(
        f'<text x="{x:.2f}" y="{HEIGHT - 20}" '
        f'text-anchor="middle" font-size="10" '
        f'fill="{AXIS_TEXT}">{label}</text>'
    )

# Axis labels

svg.append(
    f'<text x="{WIDTH / 2:.2f}" y="{HEIGHT - 4}" '
    f'text-anchor="middle" font-size="11" '
    f'fill="{AXIS_TEXT}">Months</text>'
)

svg.append(
    f'<text x="16" y="{TOP + CHART_HEIGHT / 2:.2f}" '
    f'text-anchor="middle" font-size="11" '
    f'fill="{AXIS_TEXT}" '
    f'transform="rotate(-90 16 {TOP + CHART_HEIGHT / 2:.2f})">'
    f'Contributions</text>'
)

# Area fill

if area_path:
    svg.append(
        f'<path d="{" ".join(area_path)}" '
        f'fill="url(#activityFill)"/>'
    )

# Graph line

if polyline_points:
    svg.append(
        f'<polyline points="{polyline_points}" '
        f'fill="none" stroke="{LINE_COLOR}" '
        f'stroke-width="3" stroke-linejoin="round" '
        f'stroke-linecap="round"/>'
    )

# Activity points

for i, (x, y) in enumerate(points):
    value = values[i]
    month_label = labels[i]

    svg.append(
        f'<circle cx="{x:.2f}" cy="{y:.2f}" '
        f'r="4" fill="{POINT_COLOR}">'
        f'<title>{month_label}: {value} contributions</title>'
        f'</circle>'
    )

svg.append("</g>")
svg.append("</svg>")

# Save SVG

Path("activity.svg").write_text(
    "\n".join(svg),
    encoding="utf-8"
)

print("Monthly activity graph generated successfully")
print("Values:", dict(zip(labels, values)))
