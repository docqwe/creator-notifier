import os
import json
import time
import requests
import feedparser

DISCORD_WEBHOOK = os.environ["DISCORD_WEBHOOK"]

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

def is_actually_live(video_url):
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        html = requests.get(video_url, headers=headers, timeout=10).text
        return '"isLive":true' in html and '"isLiveNow":true' in html
    except Exception:
        return False

def send_discord_alert(name, title, url):
    payload = {"content": f"🔴 **LIVE NA SI {name}!**\n**Title:** {title}\n{url}"}
    requests.post(DISCORD_WEBHOOK, json=payload, timeout=10)

def main():
    seen = load_seen()
    updated = False
    for name, channel_id in CREATORS.items():
        rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
        feed = feedparser.parse(rss_url)
        for entry in feed.entries[:3]:
            vid_id = entry.yt_videoid
            if vid_id in seen:
                continue
            if is_actually_live(entry.link):
                send_discord_alert(name, entry.title, entry.link)
                seen.add(vid_id)
                updated = True
        time.sleep(2)
    if updated:
        save_seen(seen)

if __name__ == "__main__":
    main()
