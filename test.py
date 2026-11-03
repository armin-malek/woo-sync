#!/usr/bin/env python3
"""Fetch Steam's most played games, drop free ones, save name/appid/url to CSV.

Usage: python steam_paid_games.py            (requires: pip install requests)
"""
import csv
import time

import requests

CHARTS_URL = "https://api.steampowered.com/ISteamChartsService/GetMostPlayedGames/v1/"
DETAILS_URL = "https://store.steampowered.com/api/appdetails"
OUTPUT = "steam_paid_games.csv"


def get_most_played():
    r = requests.get(CHARTS_URL, timeout=30)
    r.raise_for_status()
    return [row["appid"] for row in r.json()["response"]["ranks"]]


def get_details(appid):
    """Return (name, is_free) or None if the store has no data for this app."""
    for attempt in range(3):
        r = requests.get(
            DETAILS_URL,
            params={"appids": appid, "filters": "basic", "cc": "us", "l": "english"},
            timeout=30,
        )
        if r.status_code == 429:  # rate limited, back off and retry
            time.sleep(30 * (attempt + 1))
            continue
        r.raise_for_status()
        entry = r.json().get(str(appid), {})
        if not entry.get("success"):
            return None
        data = entry["data"]
        return data.get("name", ""), data.get("is_free", False)
    return None


def main():
    appids = get_most_played()
    print(f"Fetched {len(appids)} most played apps")

    rows = []
    for i, appid in enumerate(appids, 1):
        details = get_details(appid)
        if details is None:
            print(f"[{i}/{len(appids)}] {appid}: no store data, skipped")
        else:
            name, is_free = details
            status = "free, skipped" if is_free else "paid"
            print(f"[{i}/{len(appids)}] {appid} {name}: {status}")
            if not is_free:
                rows.append(
                    {
                        "product_name": name,
                        "appid": appid,
                        "url": f"https://store.steampowered.com/app/{appid}",
                    }
                )
        time.sleep(1.5)  # store API allows roughly 200 requests per 5 minutes

    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["product_name", "appid", "url"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} paid games to {OUTPUT}")


if __name__ == "__main__":
    main()