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
    is_live = '"isLive":true' in html or '"isLiveNow":true' in html
    is_upcoming = '"isUpcoming":true' in html or 'scheduledStartTime' in html
    vid_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
    title_match = re.search(r'<title>(.*?) - YouTube</title>', html)

    if (is_live or is_upcoming) and vid_match:
        vid_id = vid_match.group(1)
        title = title_match.group(1) if title_match else "Live Stream"
        status = "upcoming" if is_upcoming else "live"
        return status, vid_id, title, f"https://www.youtube.com/watch?v={vid_id}"
    return None, None, None, None

def send_discord_alert(status, name, title, url):
    if not DISCORD_WEBHOOK.startswith("https://discord.com/api/webhooks/"):
        print("ERROR: Mali o walang laman ang DISCORD_WEBHOOK secret!")
        return False
    if status == "upcoming":
        msg = f"🟡 **SCHEDULED LIVE SI {name}!**\n**Title:** {title}\n{url}"
    else:
        msg = f"🔴 **LIVE NA SI {name}!**\n**Title:** {title}\n{url}"
    r = requests.post(DISCORD_WEBHOOK, json={"content": msg}, timeout=10)
    print(f"Discord HTTP status: {r.status_code}")
    return r.status_code in (200, 204)

def main():
    if not os.path.exists(CREATORS_FILE):
        print("Walang creators.txt file.")
        return

    with open(CREATORS_FILE, "r") as f:
        lines = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    print(f"Loaded {len(lines)} creators from {CREATORS_FILE}")
    cache = load_json(CACHE_FILE, {})
    seen = set(load_json(STATE_FILE, []))
    cache_updated = False
    seen_updated = False

    for entry in lines:
        try:
            was_cached = entry in cache
            name, cid = resolve_channel_id(entry, cache)
            if not cid:
                print(f"Hindi mahanap ang channel: {entry}")
                continue
            if not was_cached:
                cache_updated = True
                print(f"Na-add sa cache: {name} ({cid})")

            print(f"Checking {name} ({cid})...")
            status, vid_id, title, url = check_channel_live(cid)
            if not vid_id:
                print(f"-> Offline si {name}.")
                continue

            state_key = f"{vid_id}:{status}"
            if state_key in seen:
                print(f"-> Na-notify na dati ({state_key}).")
            else:
                print(f"-> {status.upper()} DETECTED: {name} - {title}")
                if send_discord_alert(status, name, title, url):
                    seen.add(state_key)
                    seen_updated = True
        except Exception as e:
            print(f"Error sa {entry}: {e}")
        time.sleep(2)

    if cache_updated:
        save_json(CACHE_FILE, cache)
    if seen_updated:
        save_json(STATE_FILE, list(seen))

if __name__ == "__main__":
    main()
