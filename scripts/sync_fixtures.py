#!/usr/bin/env python3
"""
Weekly sync script for Dublin City Handball (DCH) fixtures, results & standings.

Sources of truth:
  1. Olympic Handball Ireland — Senior League:
     https://www.olympichandball.org/olympic-handball-senior-league
     (backed by GameDay official competition portals on results.mygameday.app)
  2. Olympic Handball Ireland — Celtic Cup:
     https://www.olympichandball.org/celtic-cup

Preserves all Celtic Cup entries and historical seasons in data/fixtures.json,
and only writes changes when fixtures, scores, or standings actually differ.
Uses only Python 3.12 standard library modules ($0 dependencies).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "fixtures.json"
DUBLIN_TZ = ZoneInfo("Europe/Dublin")

OHI_SENIOR_LEAGUE_URL = "https://www.olympichandball.org/olympic-handball-senior-league"
OHI_CELTIC_CUP_URL = "https://www.olympichandball.org/celtic-cup"

# Official MyGameDay results portals for active OHI Senior League seasons
GAMEDAY_COMPETITIONS = {
    "2026-27": {
        "women": {
            "url": "https://results.mygameday.app/competitions/548514-ohi-senior-league-women-2026-2027",
        },
        "men": {
            "url": "https://results.mygameday.app/competitions/548513-ohi-senior-league-men-2026-2027",
        },
    }
}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; DublinCityHandball-SiteSync/2.0; +https://dublincityhandball.com)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

TEAM_NAME_MAP = {
    "Dublin City Handball Club (DCH)": "Dublin City Handball Club",
    "Dublin International Handball Club (DIHC)": "Dublin International HC",
    "Dublin International HC (DIHC)": "Dublin International HC",
}


def fetch_html(url: str) -> str:
    try:
        res = subprocess.run(
            ["curl", "-fsSL", "--max-time", "25", url],
            capture_output=True,
            text=True,
            check=True,
        )
        return res.stdout
    except (FileNotFoundError, subprocess.CalledProcessError) as curl_err:
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as url_err:
            raise RuntimeError(f"curl failed ({curl_err}); urllib failed ({url_err})") from url_err


def decode_next_flight(html: str) -> str:
    """Concatenate decoded Next.js App Router RSC flight payload strings."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"((?:\\.|[^"\\])*)"\]\)', html)
    decoded_parts: list[str] = []
    for raw in chunks:
        try:
            decoded_parts.append(json.loads(f'"{raw}"'))
        except json.JSONDecodeError:
            continue
    return "".join(decoded_parts)


def extract_json_array_for_key(text: str, key: str) -> list:
    """Find `"key":[...]` inside flight text and parse the complete JSON array."""
    decoder = json.JSONDecoder()
    needle = f'"{key}":['
    pos = 0
    best: list = []
    while True:
        idx = text.find(needle, pos)
        if idx == -1:
            break
        arr_start = idx + len(needle) - 1
        try:
            parsed, _ = decoder.raw_decode(text, arr_start)
            if isinstance(parsed, list) and len(parsed) > len(best):
                best = parsed
        except json.JSONDecodeError:
            pass
        pos = idx + len(needle)
    return best


def normalize_team(name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    return TEAM_NAME_MAP.get(cleaned, cleaned)


def normalize_round(name: str) -> str:
    cleaned = re.sub(r"\s+", " ", (name or "").strip())
    if not cleaned:
        return "Regular Season"
    return cleaned[0].upper() + cleaned[1:]


def normalize_venue(venue_obj: dict | None) -> str:
    if not isinstance(venue_obj, dict):
        return "Venue TBD"
    name = re.sub(r"\s+", " ", (venue_obj.get("strName") or "").strip())
    if not name:
        return "Venue TBD"
    if name == "Mardyke Arena":
        return "Mardyke Arena, Cork"
    return name


def parse_gameday_fixtures(html: str, season_id: str, team_key: str, source_url: str) -> list[dict]:
    """Parse all Dublin City Handball matches from a MyGameDay Next.js competition page."""
    flight = decode_next_flight(html)
    raw_fixtures = extract_json_array_for_key(flight, "fixtures")
    if not raw_fixtures:
        return []

    # Build round ID -> name lookup from any rounds array in payload
    round_map: dict[int, str] = {}
    for match in re.finditer(r'"intRoundID":(\d+)[^{}]*?"strRoundName":"([^"]+)"', flight):
        round_map[int(match.group(1))] = normalize_round(match.group(2))
    for match in re.finditer(r'"strRoundName":"([^"]+)"[^{}]*?"intRoundID":(\d+)', flight):
        round_map[int(match.group(2))] = normalize_round(match.group(1))

    now_dublin = datetime.now(DUBLIN_TZ)
    dch_matches: list[dict] = []

    for fx in raw_fixtures:
        if not isinstance(fx, dict):
            continue
        home_raw = (fx.get("homeTeam") or {}).get("strName", "")
        away_raw = (fx.get("awayTeam") or {}).get("strName", "")
        if "dublin city" not in home_raw.lower() and "dublin city" not in away_raw.lower():
            continue

        dch_side = "home" if "dublin city" in home_raw.lower() else "away"
        dt_iso = fx.get("dtMatchTime")
        if dt_iso:
            dt_utc = datetime.fromisoformat(dt_iso.replace("Z", "+00:00"))
            dt_local = dt_utc.astimezone(DUBLIN_TZ)
            date_str = dt_local.strftime("%Y-%m-%d")
            time_str = dt_local.strftime("%H:%M")
        else:
            dt_local = None
            date_str = ""
            time_str = "TBD"

        score_h = fx.get("intTeam1FinalScore")
        score_a = fx.get("intTeam2FinalScore")
        winning_id = fx.get("intWinningTeamID") or 0
        home_res_status = fx.get("intHomeTeamResultStatus") or 0
        away_res_status = fx.get("intAwayTeamResultStatus") or 0

        has_score = (
            winning_id > 0
            or (isinstance(score_h, int) and score_h > 0)
            or (isinstance(score_a, int) and score_a > 0)
            or (home_res_status in (1, 2, 3) and away_res_status in (1, 2, 3))
        )

        entry: dict = {
            "id": f"{season_id}-sl-{team_key[0]}-{fx.get('intMatchID')}",
            "date": date_str,
            "time": time_str,
            "competition": "senior-league",
            "competitionLabel": "OHI Senior League",
            "team": team_key,
            "round": round_map.get(fx.get("intRoundID"), "Regular Season"),
            "homeTeam": normalize_team(home_raw),
            "awayTeam": normalize_team(away_raw),
            "homeScore": int(score_h) if has_score else None,
            "awayScore": int(score_a) if has_score else None,
            "dchSide": dch_side,
            "status": "result" if has_score else ("upcoming" if (dt_local is None or dt_local > now_dublin) else "pending"),
            "venue": normalize_venue(fx.get("venue")),
            "sourceUrl": source_url,
        }

        if entry["status"] == "pending":
            entry["note"] = "Score awaiting official upload on MyGameDay"

        dch_matches.append(entry)

    dch_matches.sort(key=lambda m: (m["date"], m["time"], m["id"]))
    return dch_matches


def parse_gameday_ladder(html: str) -> list[dict]:
    """Parse standings table from a MyGameDay Next.js ?tab=ladder page."""
    flight = decode_next_flight(html)

    # Extract objects containing ladderId, teamName, position, stats
    decoder = json.JSONDecoder()
    rows: list[dict] = []
    pos = 0
    seen_teams: set[str] = set()

    while True:
        idx = flight.find('{"ladderId":', pos)
        if idx == -1:
            break
        try:
            obj, end = decoder.raw_decode(flight, idx)
            pos = end
        except json.JSONDecodeError:
            pos = idx + 12
            continue

        team_name = normalize_team(obj.get("teamName", ""))
        stats = obj.get("stats") or {}
        if not team_name or team_name in seen_teams:
            continue
        seen_teams.add(team_name)

        p = int(stats.get("intStatTotal1", 0))
        w = int(stats.get("intStatTotal2", 0))
        l = int(stats.get("intStatTotal3", 0))
        d = int(stats.get("intStatTotal4", 0))
        gf = int(stats.get("intStatTotal5", 0))
        ga = int(stats.get("intStatTotal6", 0))
        gd_val = int(stats.get("intStatTotal8", gf - ga))
        pts = int(stats.get("intStatTotal11", 0))

        row: dict = {
            "pos": int(obj.get("position", len(rows) + 1)),
            "team": team_name,
            "p": p,
            "w": w,
            "d": d,
            "l": l,
            "gf": gf,
            "ga": ga,
            "gd": f"+{gd_val}" if gd_val > 0 else str(gd_val),
            "pts": pts,
        }
        if "dublin city" in team_name.lower():
            row["isDch"] = True
        rows.append(row)

    rows.sort(key=lambda r: r["pos"])
    return rows


def check_ohi_pages() -> None:
    """Verify OHI Senior League & Celtic Cup pages are reachable and log summary."""
    for label, url in [("OHI Senior League", OHI_SENIOR_LEAGUE_URL), ("OHI Celtic Cup", OHI_CELTIC_CUP_URL)]:
        try:
            html = fetch_html(url)
            print(f"Checked {label} ({len(html)} bytes).")
        except Exception as exc:
            print(f"Warning: could not reach {label}: {exc}", file=sys.stderr)


def main() -> int:
    if not DATA_PATH.exists():
        print(f"ERROR: {DATA_PATH} not found.", file=sys.stderr)
        return 1

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    check_ohi_pages()

    changed = False

    for season_id, teams in GAMEDAY_COMPETITIONS.items():
        season = next((s for s in data.get("seasons", []) if s.get("id") == season_id), None)
        if not season:
            print(f"Season {season_id} not found in data/fixtures.json; skipping.")
            continue

        # 1. Sync Senior League matches (preserving all non-Senior-League matches such as Celtic Cup)
        preserved_matches = [
            m for m in season.get("matches", []) if m.get("competition") != "senior-league"
        ]
        synced_sl_matches: list[dict] = []
        sl_sync_ok = True

        for team_key, cfg in teams.items():
            url = cfg["url"]
            try:
                html = fetch_html(url)
                parsed_matches = parse_gameday_fixtures(html, season_id, team_key, url)
                if parsed_matches:
                    synced_sl_matches.extend(parsed_matches)
                    print(f"Synced {season_id} {team_key}: {len(parsed_matches)} DCH matches.")
                else:
                    sl_sync_ok = False
                    print(f"Warning: 0 DCH matches parsed for {season_id} {team_key}; keeping existing matches.")
            except Exception as exc:
                sl_sync_ok = False
                print(f"Warning: failed to fetch {season_id} {team_key} fixtures: {exc}", file=sys.stderr)

        if sl_sync_ok and synced_sl_matches:
            merged = sorted(
                preserved_matches + synced_sl_matches,
                key=lambda m: (m.get("date", ""), m.get("time", ""), m.get("team", ""), m.get("id", "")),
            )
            if merged != season.get("matches", []):
                season["matches"] = merged
                changed = True
                print(f"Updated {season_id} matches ({len(merged)} total).")

        # 2. Sync Senior League standings
        standings = season.setdefault("standings", {})
        for team_key, cfg in teams.items():
            ladder_url = f"{cfg['url']}?tab=ladder"
            try:
                ladder_html = fetch_html(ladder_url)
                parsed_ladder = parse_gameday_ladder(ladder_html)
                if len(parsed_ladder) >= 4:
                    if standings.get(team_key) != parsed_ladder:
                        standings[team_key] = parsed_ladder
                        changed = True
                        print(f"Updated {season_id} {team_key} standings ({len(parsed_ladder)} teams).")
                else:
                    print(f"Warning: unexpected ladder size ({len(parsed_ladder)}) for {season_id} {team_key}.")
            except Exception as exc:
                print(f"Warning: failed to fetch {season_id} {team_key} ladder: {exc}", file=sys.stderr)

    if changed:
        data["lastUpdated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        DATA_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Wrote updated data/fixtures.json.")
    else:
        print("All fixtures and standings are already up to date.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
