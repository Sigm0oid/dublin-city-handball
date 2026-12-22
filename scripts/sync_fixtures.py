#!/usr/bin/env python3
"""
Non-destructive sync script for Dublin City Handball (DCH) Senior League data.

Source of truth:
  - OHI Senior League (https://www.olympichandball.org/olympic-handball-senior-league)
    which links to the official MyGameDay competition feeds below.
  - Celtic Cup matches & honours (https://www.olympichandball.org/celtic-cup)
    are maintained directly in data/fixtures.json and preserved by this script.

Uses only the Python standard library so it runs cleanly on GitHub Actions at $0 cost.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html import unescape
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "fixtures.json"

MYGAMEDAY_COMPETITIONS = {
    "2026-27": {
        "women": {
            "comp_id": "0-13008-0-663270-0",
            "fixture_url": "https://websites.mygameday.app/comp_info.cgi?c=0-13008-0-663270-0&a=FIXTURE&pool=1&round=0",
            "ladder_url": "https://websites.mygameday.app/comp_info.cgi?c=0-13008-0-663270-0&a=LADDER",
        },
        "men": {
            "comp_id": "0-13008-0-663271-0",
            "fixture_url": "https://websites.mygameday.app/comp_info.cgi?c=0-13008-0-663271-0&a=FIXTURE&pool=1&round=0",
            "ladder_url": "https://websites.mygameday.app/comp_info.cgi?c=0-13008-0-663271-0&a=LADDER",
        },
    }
}

HEADERS = {
    "User-Agent": "DublinCityHandball-SiteSync/1.0 (+https://dublincityhandball.com)"
}


def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def strip_tags(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def parse_ladder(html: str) -> list[dict]:
    """Extract standings rows from MyGameDay ladder table."""
    rows: list[dict] = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I):
        cells = [strip_tags(td) for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S | re.I)]
        if len(cells) < 10:
            continue
        if not cells[0].isdigit():
            continue
        pos = int(cells[0])
        team = cells[1]
        try:
            p, w, d, l = int(cells[2]), int(cells[3]), int(cells[4]), int(cells[5])
            gf, ga = int(cells[6]), int(cells[7])
            gd_val = gf - ga
            gd = f"+{gd_val}" if gd_val > 0 else str(gd_val)
            pts = int(cells[9])
        except ValueError:
            continue
        row = {
            "pos": pos,
            "team": team,
            "p": p,
            "w": w,
            "d": d,
            "l": l,
            "gf": gf,
            "ga": ga,
            "gd": gd,
            "pts": pts,
        }
        if "dublin city" in team.lower():
            row["isDch"] = True
        rows.append(row)
    return rows


def main() -> int:
    if not DATA_PATH.exists():
        print(f"ERROR: {DATA_PATH} not found.", file=sys.stderr)
        return 1

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    changed = False

    for season_id, teams in MYGAMEDAY_COMPETITIONS.items():
        season = next((s for s in data.get("seasons", []) if s.get("id") == season_id), None)
        if not season:
            continue

        standings = season.setdefault("standings", {})
        for team_key, cfg in teams.items():
            try:
                ladder_html = fetch_html(cfg["ladder_url"])
                parsed = parse_ladder(ladder_html)
                if len(parsed) >= 4:
                    if standings.get(team_key) != parsed:
                        standings[team_key] = parsed
                        changed = True
                        print(f"Updated {season_id} {team_key} standings ({len(parsed)} teams).")
                else:
                    print(f"Skipped {season_id} {team_key} standings (unexpected HTML shape).")
            except Exception as exc:
                print(f"Warning: could not fetch {season_id} {team_key} ladder: {exc}", file=sys.stderr)

    if changed:
        data["lastUpdated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        DATA_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Wrote updated data/fixtures.json")
    else:
        print("No standings changes detected.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
