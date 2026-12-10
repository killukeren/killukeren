import glob
import html
import json
import os
import re
import textwrap
import urllib.request
from datetime import datetime, timedelta

GRAPHQL_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          url
          stargazerCount
          primaryLanguage {
            name
          }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        stargazerCount
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
  }
}
"""

ICONS_DARK = [
    """<rect x="3" y="1" width="8" height="2" fill="#38bdf8"/><rect x="2" y="3" width="10" height="5" fill="#38bdf8"/><rect x="4" y="4" width="2" height="2" fill="#071426"/><rect x="8" y="4" width="2" height="2" fill="#071426"/><rect x="3" y="8" width="8" height="3" fill="#2563eb"/><rect x="2" y="11" width="2" height="2" fill="#60a5fa"/><rect x="6" y="11" width="2" height="2" fill="#60a5fa"/><rect x="10" y="11" width="2" height="2" fill="#60a5fa"/>""",
    """<rect x="5" y="1" width="4" height="2" fill="#38bdf8"/><rect x="2" y="3" width="10" height="5" fill="#2563eb"/><rect x="3" y="8" width="8" height="3" fill="#38bdf8"/><rect x="5" y="11" width="4" height="2" fill="#7dd3fc"/><rect x="6" y="5" width="2" height="3" fill="#e0f2fe"/>""",
    """<rect x="3" y="2" width="8" height="2" fill="#60a5fa"/><rect x="2" y="4" width="10" height="6" fill="#38bdf8"/><rect x="4" y="6" width="6" height="2" fill="#071426"/><rect x="3" y="10" width="8" height="2" fill="#2563eb"/>""",
]

ICONS_LIGHT = [
    """<rect x="3" y="1" width="8" height="2" fill="#0284c7"/><rect x="2" y="3" width="10" height="5" fill="#0284c7"/><rect x="4" y="4" width="2" height="2" fill="#eff6ff"/><rect x="8" y="4" width="2" height="2" fill="#eff6ff"/><rect x="3" y="8" width="8" height="3" fill="#1d4ed8"/><rect x="2" y="11" width="2" height="2" fill="#2563eb"/><rect x="6" y="11" width="2" height="2" fill="#2563eb"/><rect x="10" y="11" width="2" height="2" fill="#2563eb"/>""",
    """<rect x="5" y="1" width="4" height="2" fill="#0284c7"/><rect x="2" y="3" width="10" height="5" fill="#1d4ed8"/><rect x="3" y="8" width="8" height="3" fill="#0284c7"/><rect x="5" y="11" width="4" height="2" fill="#38bdf8"/><rect x="6" y="5" width="2" height="3" fill="#ffffff"/>""",
    """<rect x="3" y="2" width="8" height="2" fill="#2563eb"/><rect x="2" y="4" width="10" height="6" fill="#0284c7"/><rect x="4" y="6" width="6" height="2" fill="#eff6ff"/><rect x="3" y="10" width="8" height="2" fill="#1d4ed8"/>""",
]


def fetch_github_data(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "killukeren-profile-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def compute_streaks(weeks: list) -> tuple[int, int]:
    days = []
    for w in weeks:
        for d in w["contributionDays"]:
            days.append((d["date"], d["contributionCount"]))
    days.sort(key=lambda x: x[0])

    best = 0
    running = 0
    for _, count in days:
        if count > 0:
            running += 1
            if running > best:
                best = running
        else:
            running = 0

    current = 0
    for i in range(len(days) - 1, -1, -1):
        _, count = days[i]
        if count > 0:
            current += 1
        elif i == len(days) - 1:
            # Today may still have 0 commits; check yesterday
            continue
        else:
            break

    return current, best


def render_stats_svg(commits: int, prs: int, stars: int, best_streak: int, dark: bool) -> str:
    bg = "#071426" if dark else "#eff6ff"
    border = "#1e3a8a" if dark else "#93c5fd"
    div = "#1e3a8a" if dark else "#bfdbfe"
    div_op = ' stroke-opacity="0.55"' if dark else ""
    num = "#e0f2fe" if dark else "#0f172a"
    accent = "#38bdf8" if dark else "#0284c7"
    label = "#60a5fa" if dark else "#1d4ed8"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 84" width="840" height="84" fill="none" shape-rendering="crispEdges">
  <rect x="0" y="0" width="840" height="84" fill="{bg}"/>
  <rect x="1" y="1" width="838" height="82" stroke="{border}" stroke-width="2"/>
  <g stroke="{div}"{div_op} stroke-width="2">
    <line x1="210" y1="14" x2="210" y2="70"/>
    <line x1="420" y1="14" x2="420" y2="70"/>
    <line x1="630" y1="14" x2="630" y2="70"/>
  </g>
  <text x="28" y="42" fill="{num}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="24" font-weight="800">{commits}</text>
  <text x="28" y="64" fill="{label}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" font-weight="600" letter-spacing="1">COMMITS</text>
  <text x="238" y="42" fill="{num}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="24" font-weight="800">{prs}</text>
  <text x="238" y="64" fill="{label}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" font-weight="600" letter-spacing="1">PULL REQS</text>
  <text x="448" y="42" fill="{num}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="24" font-weight="800">{stars}</text>
  <text x="448" y="64" fill="{label}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" font-weight="600" letter-spacing="1">STARS</text>
  <text x="658" y="42" fill="{accent}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="24" font-weight="800">{best_streak}D</text>
  <text x="658" y="64" fill="{label}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" font-weight="600" letter-spacing="1">BEST STREAK</text>
</svg>
"""


def render_activity_svg(weeks: list, current_streak: int, best_streak: int, total_year: int, dark: bool) -> str:
    bg = "#071426" if dark else "#eff6ff"
    border = "#1e3a8a" if dark else "#93c5fd"
    hdr = "#38bdf8" if dark else "#1d4ed8"
    cur = "#38bdf8" if dark else "#0284c7"
    lbl = "#60a5fa" if dark else "#1d4ed8"
    val = "#e0f2fe" if dark else "#0f172a"
    accent = "#38bdf8" if dark else "#0284c7"

    if dark:
        levels = ["#0e1d36", "#1e40af", "#2563eb", "#0284c7", "#38bdf8"]
    else:
        levels = ["#dbeafe", "#93c5fd", "#60a5fa", "#2563eb", "#0284c7"]

    recent_weeks = weeks[-26:]
    rects = []
    for col_idx, w in enumerate(recent_weeks):
        for row_idx, d in enumerate(w["contributionDays"][:7]):
            cnt = d["contributionCount"]
            if cnt == 0:
                color = levels[0]
                cls = ""
            elif cnt <= 2:
                color = levels[1]
                cls = ""
            elif cnt <= 5:
                color = levels[2]
                cls = ""
            elif cnt <= 9:
                color = levels[3]
                cls = ""
            else:
                color = levels[4]
                cls = ' class="pulse-cell"'
            x = col_idx * 16
            y = row_idx * 16
            rects.append(f'<rect x="{x}" y="{y}" width="13" height="13" fill="{color}"{cls}/>')

    grid_xml = "\n    ".join(rects)
    cur_label = f"{current_streak} day" if current_streak == 1 else f"{current_streak} days"
    best_label = f"{best_streak} day" if best_streak == 1 else f"{best_streak} days"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 210" width="840" height="210" fill="none" shape-rendering="crispEdges">
  <style>
    @keyframes cellPulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.55; }} }}
    @keyframes curBlink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .pulse-cell {{ animation: cellPulse 2.4s ease-in-out infinite; }}
    .cur-act {{ animation: curBlink 1s step-end infinite; }}
  </style>
  <rect x="0" y="0" width="840" height="210" fill="{bg}"/>
  <rect x="1" y="1" width="838" height="208" stroke="{border}" stroke-width="2"/>
  <text x="28" y="38" fill="{hdr}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="13" font-weight="700" letter-spacing="1.5">&gt; ACTIVITY</text>
  <rect class="cur-act" x="122" y="27" width="7" height="12" fill="{cur}"/>
  <g transform="translate(28, 60)">
    {grid_xml}
  </g>
  <g transform="translate(500, 62)" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace">
    <text x="0" y="10" fill="{lbl}" font-size="11" font-weight="600" letter-spacing="1">CURRENT STREAK</text>
    <text x="0" y="32" fill="{val}" font-size="18" font-weight="800">{cur_label}</text>
    <text x="0" y="60" fill="{lbl}" font-size="11" font-weight="600" letter-spacing="1">BEST STREAK</text>
    <text x="0" y="82" fill="{accent}" font-size="18" font-weight="800">{best_label}</text>
    <text x="0" y="110" fill="{lbl}" font-size="11" font-weight="600" letter-spacing="1">THIS YEAR</text>
    <text x="0" y="132" fill="{val}" font-size="18" font-weight="800">{total_year}</text>
  </g>
</svg>
"""


def render_repo_card_svg(repo: dict, idx: int, dark: bool) -> str:
    bg = "#071426" if dark else "#eff6ff"
    border = "#1e3a8a" if dark else "#93c5fd"
    box_bg = "#0b1d38" if dark else "#dbeafe"
    box_border = "#1e3a8a" if dark else "#3b82f6"
    title_col = "#38bdf8" if dark else "#1d4ed8"
    desc_col = "#93c5fd" if dark else "#1e40af"
    star_col = "#60a5fa" if dark else "#0284c7"
    lang_dot = "#38bdf8" if dark else "#0284c7"
    lang_col = "#dbeafe" if dark else "#0f172a"

    icon = (ICONS_DARK if dark else ICONS_LIGHT)[idx % len(ICONS_DARK)]
    name = html.escape(repo["name"])
    raw_desc = (repo.get("description") or "No description provided.").strip()
    lines = textwrap.wrap(raw_desc, width=42)[:2]
    if len(textwrap.wrap(raw_desc, width=42)) > 2 and len(lines) == 2:
        lines[1] = lines[1][:39].rstrip() + "..."

    desc_svg = ""
    for i, line in enumerate(lines):
        desc_svg += f'\n  <text x="74" y="{54 + i * 16}" fill="{desc_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11">{html.escape(line)}</text>'

    stars = repo.get("stargazerCount", 0)
    lang = (repo.get("primaryLanguage") or {}).get("name") or "Code"
    lang_x = 394 - len(lang) * 7

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 410 124" width="410" height="124" fill="none" shape-rendering="crispEdges">
  <rect x="0" y="0" width="410" height="124" fill="{bg}"/>
  <rect x="1" y="1" width="408" height="122" stroke="{border}" stroke-width="2"/>
  <rect x="16" y="18" width="44" height="44" fill="{box_bg}" stroke="{box_border}" stroke-width="2"/>
  <g transform="translate(24, 26) scale(2)">
    {icon}
  </g>
  <text x="74" y="34" fill="{title_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="14" font-weight="700">{name}</text>{desc_svg}
  <text x="74" y="102" fill="{star_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11" font-weight="600">★ {stars}</text>
  <rect x="{lang_x - 14}" y="93" width="8" height="8" fill="{lang_dot}"/>
  <text x="{lang_x}" y="101" fill="{lang_col}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="11">{html.escape(lang)}</text>
</svg>
"""


def update_readme_pins(pinned: list) -> None:
    with open("README.md", "r", encoding="utf-8") as f:
        content = f.read()

    chunks = []
    for i, repo in enumerate(pinned, start=1):
        url = repo["url"]
        name = html.escape(repo["name"])
        chunks.append(
            f'  <a href="{url}">\n'
            f'    <picture>\n'
            f'      <source media="(prefers-color-scheme: dark)" srcset="./assets/pin-{i}-dark.svg">\n'
            f'      <source media="(prefers-color-scheme: light)" srcset="./assets/pin-{i}-light.svg">\n'
            f'      <img src="./assets/pin-{i}-dark.svg" width="49%" alt="{name}" />\n'
            f'    </picture>\n'
            f'  </a>'
        )
        if i % 2 == 0 and i < len(pinned):
            chunks.append("  <br/>")

    block = "<!-- PINNED_START -->\n<p>\n" + "\n".join(chunks) + "\n</p>\n<!-- PINNED_END -->"
    new_content = re.sub(
        r"<!-- PINNED_START -->.*?<!-- PINNED_END -->",
        block,
        content,
        flags=re.DOTALL,
    )
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(new_content)


def main() -> None:
    token = os.environ["GITHUB_TOKEN"]
    username = os.environ.get("GITHUB_USERNAME", "killukeren")

    user = fetch_github_data(username, token)
    pinned = [n for n in user["pinnedItems"]["nodes"] if n]
    total_stars = sum(r["stargazerCount"] for r in user["repositories"]["nodes"])

    contrib = user["contributionsCollection"]
    commits = contrib["totalCommitContributions"]
    prs = contrib["totalPullRequestContributions"]
    calendar = contrib["contributionCalendar"]
    total_year = calendar["totalContributions"]
    weeks = calendar["weeks"]
    current_streak, best_streak = compute_streaks(weeks)

    os.makedirs("assets", exist_ok=True)
    for old_pin in glob.glob("assets/pin-*.svg"):
        os.remove(old_pin)

    for i, repo in enumerate(pinned, start=1):
        with open(f"assets/pin-{i}-dark.svg", "w", encoding="utf-8") as f:
            f.write(render_repo_card_svg(repo, i - 1, dark=True))
        with open(f"assets/pin-{i}-light.svg", "w", encoding="utf-8") as f:
            f.write(render_repo_card_svg(repo, i - 1, dark=False))

    with open("assets/stats-dark.svg", "w", encoding="utf-8") as f:
        f.write(render_stats_svg(commits, prs, total_stars, best_streak, dark=True))
    with open("assets/stats-light.svg", "w", encoding="utf-8") as f:
        f.write(render_stats_svg(commits, prs, total_stars, best_streak, dark=False))

    with open("assets/activity-dark.svg", "w", encoding="utf-8") as f:
        f.write(render_activity_svg(weeks, current_streak, best_streak, total_year, dark=True))
    with open("assets/activity-light.svg", "w", encoding="utf-8") as f:
        f.write(render_activity_svg(weeks, current_streak, best_streak, total_year, dark=False))

    update_readme_pins(pinned)
    print(f"Updated {len(pinned)} pinned repos, {commits} commits, {total_stars} stars.")


if __name__ == "__main__":
    main()
