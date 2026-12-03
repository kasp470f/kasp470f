"""Fetch this year's GitHub contributions and turn them into per-day activity."""
import datetime as dt
import math
from typing import NamedTuple

import requests

GITHUB_GRAPHQL = "https://api.github.com/graphql"

CALENDAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


class ActiveDay(NamedTuple):
    """A day (up to today) on which you made at least one contribution."""
    year: int
    day_of_year: int    # 0 = 1 January
    position: float     # 0.0 = 1 January ... 1.0 = 31 December
    count: int          # contributions that day
    level: int          # 1-4: which quarter of this year's active days it falls in (4 = busiest)
    intensity: float    # 0-1: sqrt(count / busiest day), for smooth brightness


def fetch_contributions(username: str, year: int, token: str | None) -> dict:
    """Return {date: contribution count} for every day of `year` that GitHub reports."""
    variables = {"login": username, "from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"}
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = requests.post(GITHUB_GRAPHQL, json={"query": CALENDAR_QUERY, "variables": variables}, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if "errors" in data:
        raise RuntimeError(f"GitHub API error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {
        dt.date.fromisoformat(day["date"]): day["contributionCount"]
        for week in weeks
        for day in week["contributionDays"]
    }


def active_days(counts: dict, year: int, today: dt.date) -> list[ActiveDay]:
    """The days from 1 January up to `today` with at least one contribution, in date order."""
    jan1 = dt.date(year, 1, 1)
    days_in_year = (dt.date(year + 1, 1, 1) - jan1).days
    days_so_far = (min(today, dt.date(year, 12, 31)) - jan1).days + 1

    active = [(i, counts.get(jan1 + dt.timedelta(days=i), 0)) for i in range(days_so_far)]
    active = [(i, count) for i, count in active if count]
    if not active:
        return []

    ordered = sorted(count for _, count in active)
    quartiles = [ordered[int(len(ordered) * q)] for q in (0.25, 0.5, 0.75)]
    busiest = ordered[-1]
    return [
        ActiveDay(
            year=year,
            day_of_year=i,
            position=i / (days_in_year - 1),
            count=count,
            level=1 + sum(count > q for q in quartiles),
            intensity=math.sqrt(count / busiest),
        )
        for i, count in active
    ]
