
import os
import json
import urllib.request
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "quyxdev")
TOKEN = os.environ["GH_TOKEN"]

TIMEZONE = ZoneInfo("Asia/Tbilisi")
TODAY = datetime.now(TIMEZONE).date()
START = TODAY - timedelta(days=364)

COLORS = {
    "NONE": "#30303D",
    "FIRST_QUARTILE": "#4C1D95",
    "SECOND_QUARTILE": "#6D28D9",
    "THIRD_QUARTILE": "#9333EA",
    "FOURTH_QUARTILE": "#C084FC"
}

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
        "from": f"{START}T00:00:00+04:00",
        "to": datetime.now(TIMEZONE).isoformat()
    }
}

request = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps(payload).encode(),
    headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
        "User-Agent": "QUYX-Contributions"
    }
)

with urllib.request.urlopen(request) as response:
    result = json.load(response)

if result.get("errors"):
    raise RuntimeError(result["errors"])

calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]

days = {
    day["date"]: day
    for week in calendar["weeks"]
    for day in week["contributionDays"]
}

# Use the official GitHub contribution count
total = calendar["totalContributions"]

CELL = 11
GAP = 3
STEP = CELL + GAP
LEFT = 40
TOP = 48

first_sunday = START - timedelta(
    days=(START.weekday() + 1) % 7
)

weeks = (TODAY - first_sunday).days // 7 + 1
width = LEFT + weeks * STEP + 15
height = 180

svg = [
    f'<svg xmlns="http://www.w3.org/2000/svg" '
    f'width="{width}" height="{height}" '
    f'viewBox="0 0 {width} {height}">',

    '<g font-family="Arial, sans-serif">',

    # Contribution counter aligned to the left
    f'<text x="3" y="18" '
    f'font-size="13" fill="#DDD6FE">'
    f'{total} contributions in the last year</text>'
]

# Weekday labels
for label, row in [("Mon", 1), ("Wed", 3), ("Fri", 5)]:
    svg.append(
        f'<text x="3" y="{TOP + row * STEP + 9}" '
        f'font-size="10" fill="#A78BFA">{label}</text>'
    )

months = [
    "Jan", "Feb", "Mar", "Apr",
    "May", "Jun", "Jul", "Aug",
    "Sep", "Oct", "Nov", "Dec"
]

current = START
last_month_x = -100

# Generate calendar cells
while current <= TODAY:
    offset = (current - first_sunday).days
    column = offset // 7
    row = offset % 7

    x = LEFT + column * STEP
    y = TOP + row * STEP

    # Month labels
    if current.day == 1 or current == START:
        if x - last_month_x >= 28:
            svg.append(
                f'<text x="{x}" y="38" '
                f'font-size="11" fill="#A78BFA">'
                f'{months[current.month - 1]}</text>'
            )
            last_month_x = x

    day = days.get(current.isoformat(), {})

    count = day.get("contributionCount", 0)
    level = day.get("contributionLevel", "NONE")

    color = COLORS.get(level, COLORS["NONE"])

    svg.append(
        f'<rect x="{x}" y="{y}" '
        f'width="{CELL}" height="{CELL}" '
        f'rx="2" fill="{color}">'
        f'<title>{current}: {count} contributions</title>'
        f'</rect>'
    )

    current += timedelta(days=1)

# Activity legend
legend_x = width - 130
legend_y = 158

svg.append(
    f'<text x="{legend_x - 28}" y="{legend_y + 9}" '
    f'font-size="10" fill="#A78BFA">Less</text>'
)

for i, color in enumerate(COLORS.values()):
    svg.append(
        f'<rect x="{legend_x + i * STEP}" '
        f'y="{legend_y}" width="{CELL}" '
        f'height="{CELL}" rx="2" fill="{color}"/>'
    )

svg.append(
    f'<text x="{legend_x + 76}" y="{legend_y + 9}" '
    f'font-size="10" fill="#A78BFA">More</text>'
)

svg.append("</g>")
svg.append("</svg>")

# Save SVG
Path("contributions.svg").write_text(
    "\n".join(svg),
    encoding="utf-8"
)

print(f"SVG generated successfully: {total} contributions")
