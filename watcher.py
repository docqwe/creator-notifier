import os
import re
import json
import time
import requests

DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "").strip()
CREATORS_FILE = "creators.txt"
CACHE_FILE = "channels_cache.json"
STATE_FILE = "seen_streams.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Cookie": "CONSENT=YES+cb.20210328-17-p0.en+FX+999",
}

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return default

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

def resolve_channel_id(entry, cache):
    entry = entry.strip()
    if not entry or entry.startswith("#"):
        return None, None
    if entry in cache:
        return cache[entry]["name"], cache[entry]["id"]

    if entry.startswith("UC") and len(entry) == 24:
        url = f"https://www.youtube.com/channel/{entry}"
    elif entry.startswith("http"):
        url = entry
    else:
        handle = entry if entry.startswith("@") else f"@{entry}"
        url = f"https://www.youtube.com/{handle}"

    html = requests.get(url, headers=HEADERS, timeout=15).text
    cid_match = (
        re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[a-zA-Z0-9_-]{22})"', html)
        or re.search(r'"externalId":"(UC[a-zA-Z0-9_-]{22})"', html)
        or re.search(r'"channelId":"(UC[a-zA-Z0-9_-]{22})"', html)
    )
    name_match = re.search(r'<title>(.*?) - YouTube</title>', html)

    if cid_match:
        cid = cid_match.group(1)
        name = name_match.group(1) if name_match else entry
        cache[entry] = {"name": name, "id": cid}
        return name, cid
    return None, None

def check_channel_live(channel_id):
    live_url = f"https://www.youtube.com/channel/{channel_id}/live"
    html = requests.get(live_url, headers=HEADERS, timeout=15).text
    is_live = '"isLive":true' in html or '"is
