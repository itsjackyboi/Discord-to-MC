import os
import random
import re
import time

import requests

# Minutes between rumors. The max is 29, not 30, to leave room for the short
# handover when one workflow run ends and the next one starts.
MIN_GAP_MINUTES = 15
MAX_GAP_MINUTES = 29

# GitHub kills jobs at 6 hours, so stop starting new waits after 5 and let the
# workflow start a fresh run.
RUN_MINUTES = 5 * 60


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
    stop_at = time.monotonic() + RUN_MINUTES * 60

    while time.monotonic() < stop_at:
        post(webhook_url, *random.choice(rumors))
        gap = random.uniform(MIN_GAP_MINUTES, MAX_GAP_MINUTES)
        print(f"Next rumor in {gap:.0f} minutes", flush=True)
        # Always wait after a post, including the last one, because the next
        # run posts as soon as it starts.
        time.sleep(gap * 60)


if __name__ == "__main__":
    main()
