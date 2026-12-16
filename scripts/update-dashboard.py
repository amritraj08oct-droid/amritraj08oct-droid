#!/usr/bin/env python3
"""Generate profile visuals from public dsa-in-c repository data, without credentials."""
import argparse
import json
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com/repos/amritraj08oct-droid/dsa-in-c"
BRANCH = "main"
BG = "#0e1324"
INK = "#f4efff"
MUTED = "#c0b5d6"
PURPLE = "#bb9aff"
TEAL = "#a6e3cf"
EDGE = "#302742"
FONT = "Segoe UI, DejaVu Sans, sans-serif"
MONO = "Consolas, DejaVu Sans Mono, monospace"


def fetch_json(url):
    request = Request(url, headers={"Accept": "application/vnd.github+json",
                                    "User-Agent": "amrit-portfolio-dashboard",
                                    "X-GitHub-Api-Version": "2022-11-28"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def monday(day):
    return day - timedelta(days=day.weekday())


def collect(today):
    tree = fetch_json(f"{API}/git/trees/{BRANCH}?recursive=1")
    start = monday(today) - timedelta(weeks=15)
    commits = []
    page = 1
    while True:
        query = urlencode({"sha": BRANCH, "since": f"{start}T00:00:00Z",
                           "per_page": 100, "page": page})
        batch = fetch_json(f"{API}/commits?{query}")
        if not isinstance(batch, list):
            raise ValueError("Unexpected commit response")
        commits.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    # Last three entries may predate the chart window.
    latest = fetch_json(f"{API}/commits?sha={BRANCH}&per_page=3")
    return tree, commits, latest


def txt(x, y, value, size=16, color=INK, bold=False, anchor="start", mono=False):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-family="{MONO if mono else FONT}" font-weight="{700 if bold else 400}" '
            f'text-anchor="{anchor}">{escape(str(value))}</text>')


def rect(x, y, w, h, color, radius=0, stroke=None):
    border = f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"{border}/>'


def shell(title, description, height, contents):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="920" height="{height}" '
            f'viewBox="0 0 920 {height}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>\n'
            + rect(1, 1, 918, height - 2, BG, 18, EDGE) + "\n" +
            "\n".join(contents) + "\n</svg>\n")


def commit_day(entry):
    return datetime.fromisoformat(entry["commit"]["committer"]["date"].replace("Z", "+00:00")).date()


def dashboard(tree, latest):
    if tree.get("truncated") is not False:
        raise ValueError("Repository tree is incomplete; refusing to publish partial counts.")
    paths = [item["path"] for item in tree["tree"]
             if item["type"] == "blob" and item["path"].endswith(".c")]
    counts = Counter(path.split("/")[0] if "/" in path else "Root" for path in paths)
    total = len(paths)
    recent = max((commit_day(c) for c in latest), default=None)
    last = recent.strftime("%d %b %Y") if recent else "No commits"
    parts = [txt(30, 36, "DSA LAB", 14, PURPLE, True, mono=True),
             txt(30, 65, "Repository at a glance", 24, INK, True),
             txt(890, 36, "dsa-in-c / main", 13, MUTED, anchor="end", mono=True)]
    for x, number, label in [(30, total, "C source files"), (320, len(counts), "Topic folders"),
                             (610, last, "Latest repository commit (UTC)")]:
        parts += [rect(x, 82, 280, 77, "#1b1b35", 12, EDGE),
                  txt(x + 16, 119, number, 29 if x != 610 else 22, PURPLE if x != 610 else TEAL, True),
                  txt(x + 16, 143, label, 15, MUTED)]
    parts += [txt(30, 191, "File inventory by topic", 17, INK, True),
              txt(890, 191, "Files, not problems solved", 13, MUTED, anchor="end")]
    order = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    rows = (len(order) + 1) // 2
    max_count = max(counts.values(), default=1)
    for i, (name, count) in enumerate(order):
        col, row = divmod(i, max(1, rows))
        x, y = 30 + 450 * col, 213 + 31 * row
        display_name = name.replace("-", " ")
        parts += [txt(x, y + 14, display_name, 15, MUTED),
                  rect(x + 132, y + 3, 235, 11, "#27223d", 5),
                  rect(x + 132, y + 3, round(235 * count / max_count, 1), 11, PURPLE if col == 0 else "#8478d6", 5),
                  txt(x + 401, y + 14, count, 15, INK, True, anchor="end", mono=True)]
    h = max(394, 244 + rows * 31)
    parts += [txt(30, h - 20, "Source: public repository tree · updated by GitHub Actions", 13, MUTED)]
    desc = f"{total} C source files in {len(counts)} topic folders. " + ", ".join(f"{k}: {v}" for k, v in order)
    return shell("DSA Lab inventory", desc, h, parts)


def activity(commits, latest, today):
    start = monday(today) - timedelta(weeks=15)
    weeks = [start + timedelta(weeks=i) for i in range(16)]
    counts = Counter(monday(commit_day(c)) for c in commits if start <= commit_day(c) <= today)
    peak = max([counts[w] for w in weeks] + [1])
    parts = [txt(30, 35, "ACTIVITY / DSA LAB", 14, PURPLE, True, mono=True),
             txt(30, 63, "16-week commit history", 24, INK, True),
             txt(890, 36, f"{sum(counts[w] for w in weeks)} repo commits", 16, TEAL, True, anchor="end")]
    baseline = 209
    parts += [f'<path d="M30 {baseline}H890" stroke="{EDGE}" stroke-width="1"/>']
    for i, week in enumerate(weeks):
        count = counts[week]
        x = 36 + i * 54
        bar_h = round(count * 104 / peak) if count else 3
        y = baseline - bar_h
        color = "#9772e7" if count else "#37304a"
        parts += [rect(x, y, 29, bar_h, color, 1),
                  f'<path d="M{x} {y}l9 -6h29l-9 6z" fill="{PURPLE if count else "#514666"}"/>',
                  f'<path d="M{x+29} {y}l9 -6v{bar_h}l-9 6z" fill="{ "#64509e" if count else "#2b2637"}"/>',
                  txt(x+17, y-12, count, 13, INK if count else MUTED, True, anchor="middle", mono=True)]
        if i % 2 == 0 or i == 15:
            parts.append(txt(x+17, baseline+22, week.strftime("%d %b"), 11, MUTED, anchor="middle"))
    parts += [txt(30, 251, "Weeks start Monday · UTC · dsa-in-c main only", 13, MUTED),
              f'<path d="M30 266H890" stroke="{EDGE}"/>',
              txt(30, 291, "Latest commits", 17, INK, True)]
    for i, c in enumerate(sorted(latest, key=commit_day, reverse=True)[:3]):
        y = 319 + i * 24
        msg = " ".join(c["commit"]["message"].split())
        if len(msg) > 67:
            msg = msg[:64] + "..."
        parts += [txt(30, y, c["sha"][:7], 13, PURPLE, True, mono=True),
                  txt(115, y, msg, 14, INK),
                  txt(890, y, commit_day(c).strftime("%d %b %Y"), 13, MUTED, anchor="end")]
    if not latest:
        parts += [txt(30, 320, "No commits available.", 14, MUTED)]
    desc = "Commits to dsa-in-c main, per UTC week beginning " + str(start) + ": " + ", ".join(str(counts[w]) for w in weeks)
    return shell("DSA repository commit history", desc, 389, parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, help="Use a saved API response for offline testing")
    parser.add_argument("--today", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    args = parser.parse_args()
    if args.fixture:
        data = json.loads(args.fixture.read_text(encoding="utf-8"))
        tree, commits, latest = data["tree"], data["commits"], data["commits"][:3]
    else:
        tree, commits, latest = collect(args.today)
    # Compute both documents before replacing either file.
    output = {"dsa-dashboard.svg": dashboard(tree, latest),
              "repo-activity.svg": activity(commits, latest, args.today)}
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)
    import xml.etree.ElementTree as ET
    for content in output.values():
        ET.fromstring(content)
    for name, content in output.items():
        (assets / name).write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
