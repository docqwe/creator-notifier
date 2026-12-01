import os
import re
import json
import time
import requests

DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "").strip()

CREATORS = {
    "Lofi Girl": "UCSJ4gkVC6NrvII8umztf0Ow",
}

STATE_FILE = "seen_streams.json"

def load_seen():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_seen(seen_set):
    with open(STATE_FILE, "w") as f:
        json.dump(list(seen_set), f)

def check_channel_live(channel_id):
    live_url = f"https://www.youtube.com/channel/{channel_id}/live"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept-Language": "en-US,en;q=0.9",
    }
    resp = requests.get(live_url, headers=headers, timeout=15)
    html = resp.text

    is_live = '"isLive":true' in html or '"isLiveNow":true' in html
    vid_match = re.search(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
    title_match = re.search(r'<title>(.*?) - YouTube</title>', html)

    if is_live and vid_match:
        vid_id = vid_match.group(1)
        title = title_match.group(1) if title_match else "Live Stream"
        return vid_id, title, f"https://www.youtube.com/watch?v={vid_id}"
    return None, None, None

def send_discord_alert(name, title, url):
    if not DISCORD_WEBHOOK.startswith("https://discord.com/api/webhooks/"):
        print("ERROR: Mali o walang laman ang DISCORD_WEBHOOK secret!")
        return False
    payload = {"content": f"🔴 **LIVE NA SI {name}!**\n**Title:** {title}\n{url}"}
    r = requests.post(DISCORD_WEBHOOK, json=payload, timeout=10)
    print(f"Discord HTTP status: {r.status_code}")
    return r.status_code in (200, 204)

def main():
    seen = load_seen()
    updated = False
    for name, channel_id in CREATORS.items():
        print(f"Checking {name} ({channel_id})...")
        try:
            vid_id, title, url = check_channel_live(channel_id)
            if not vid_id:
                print(f"-> Offline o hindi ma-parse ang live page ni {name}.")
            elif vid_id in seen:
                print(f"-> Na-notify na dati ang stream na ito ({vid_id}).")
            else:
                print(f"-> LIVE DETECTED: {title} ({url})")
                if send_discord_alert(name, title, url):
                    seen.add(vid_id)
                    updated = True
        except Exception as e:
            print(f"-> Error checking {name}: {e}")
        time.sleep(2)

    if updated:
        save_seen(seen)

if __name__ == "__main__":
    main()
