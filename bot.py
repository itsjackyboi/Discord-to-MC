import os
import random
import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

# Rumor schedule, in Eastern time:
#   12am-3pm  every hour, on the hour
#   3pm-6pm   every 30 minutes, on the hour and half hour
#   6pm-12am  every 15-20 minutes, at random
TIMEZONE = ZoneInfo("America/New_York")
AFTERNOON_HOUR = 15
EVENING_HOUR = 18
EVENING_MIN_GAP = 15 * 60
EVENING_MAX_GAP = 20 * 60

# GitHub kills jobs at 6 hours, so finish within 5 and let the workflow start a
# fresh run.
RUN_SECONDS = 5 * 60 * 60


def evening_times(start, end, rng):
    # Retry until the last gap, up to midnight, is also a 15-20 minute one.
    while True:
        times = [start]
        while end - times[-1] > EVENING_MAX_GAP:
            times.append(times[-1] + rng.uniform(EVENING_MIN_GAP, EVENING_MAX_GAP))
        if end - times[-1] >= EVENING_MIN_GAP:
            return times


def day_times(day):
    """All post times for one Eastern date, as timestamps.

    The random times are seeded by the date, so every run works out the same
    schedule and a new run carries on exactly where the last one stopped.
    """
    def at(date, hour):
        return datetime(date.year, date.month, date.day, hour, tzinfo=TIMEZONE).timestamp()

    midnight = at(day, 0)
    afternoon = at(day, AFTERNOON_HOUR)
    evening = at(day, EVENING_HOUR)
    next_midnight = at(day + timedelta(days=1), 0)

    times = list(range(int(midnight), int(afternoon), 60 * 60))
    times += range(int(afternoon), int(evening), 30 * 60)
    times += evening_times(evening, next_midnight, random.Random(day.isoformat()))
    return times


def next_time(after):
    day = datetime.fromtimestamp(after, TIMEZONE).date()
    times = day_times(day) + day_times(day + timedelta(days=1))
    return next(t for t in times if t > after)


def load_rumors():
    with open("rumors.txt", "r", encoding="utf-8") as f:
        matches = [re.match(r"<(.+?)>\s*(.+)", line.strip()) for line in f]
    return [m.groups() for m in matches if m]


def post(webhook_url, speaker, text):
    # Never print the exception itself: it can contain the webhook URL.
    try:
        response = requests.post(
            webhook_url,
            json={"content": text, "username": speaker},
            timeout=30,
        )
    except requests.RequestException as error:
        print(f"Post failed: {type(error).__name__}", flush=True)
        return
    if response.ok:
        print(f"Posted a rumor from {speaker}", flush=True)
    else:
        print(f"Post failed: Discord returned {response.status_code}", flush=True)


def main():
    webhook_url = os.environ["DISCORD_WEBHOOK_URL"]
    rumors = load_rumors()
    start = time.time()
    post_at = next_time(start)

    while post_at - start <= RUN_SECONDS:
        when = datetime.fromtimestamp(post_at, TIMEZONE)
        print(f"Next rumor at {when:%I:%M %p} Eastern", flush=True)
        time.sleep(max(0, post_at - time.time()))
        post(webhook_url, *random.choice(rumors))
        post_at = next_time(max(post_at, time.time()))


if __name__ == "__main__":
    main()
