import requests
import time
import json
import hashlib
import os
from datetime import datetime

# ── CONFIG ──────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = "8271870254:AAGha4897Y5PHLpaBEpum-hCNn25xS3zSzs"
CHAT_ID = "1538163766"
CHECK_INTERVAL = 120  # seconds (2 minutes)

# BookMyShow internal API — Chennai city code is "CHEN"
# This hits the quickbook API which returns all venues + showtimes for a movie
BMS_URL = "https://in.bookmyshow.com/api/movies-data/showtimes-by-event"
BMS_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://in.bookmyshow.com/",
    "Origin": "https://in.bookmyshow.com",
    "x-region-code": "CHEN",
    "x-region-slug": "chennai",
    "x-bms-id": "1.21.5",
}

# BMS event code for Project Hail Mary (English)
MOVIE_EVENT_CODE = "ET00418637"

# Only alert for these venues (Chennai IMAX screens)
IMAX_VENUES = [
    "pvr palazzo",
    "inox phoenix market city",
    "pvr phoenix",
    "inox phoenix",
    "imax",
]

BOOKING_URL = f"https://in.bookmyshow.com/buytickets/project-hail-mary/movie-chennai-{MOVIE_EVENT_CODE}-MT/"

# ── STATE ────────────────────────────────────────────────────────────────────
seen_shows = set()  # stores hashes of already-alerted shows
state_file = "seen_shows.json"


def load_state():
    global seen_shows
    if os.path.exists(state_file):
        with open(state_file) as f:
            seen_shows = set(json.load(f))


def save_state():
    with open(state_file, "w") as f:
        json.dump(list(seen_shows), f)


# ── TELEGRAM ─────────────────────────────────────────────────────────────────
def send_telegram(message: str):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    try:
        r = requests.post(url, json=payload, timeout=10)
        r.raise_for_status()
        print(f"[{now()}] ✅ Telegram sent")
    except Exception as e:
        print(f"[{now()}] ❌ Telegram error: {e}")


def send_startup_message():
    send_telegram(
        "🚀 <b>IMAX Monitor is LIVE!</b>\n\n"
        "Watching BookMyShow every 2 minutes for:\n"
        "🎬 <b>Project Hail Mary — Chennai IMAX</b>\n\n"
        "I'll ping you the moment a new show appears. Go live your life! 🤙"
    )


# ── FETCH SHOWS ───────────────────────────────────────────────────────────────
def fetch_imax_shows():
    """Returns list of new IMAX shows as dicts with venue, date, time, url."""
    try:
        params = {
            "appCode": "MOBAND2",
            "appVersion": "14.5",
            "language": "en",
            "eventCode": MOVIE_EVENT_CODE,
            "regionCode": "CHEN",
            "subRegion": "CHEN",
            "bmsId": "1.21.5",
            "token": "67x1xa33b4x422b361ba",
            "lat": "13.0827",
            "lon": "80.2707",
        }
        resp = requests.get(BMS_URL, headers=BMS_HEADERS, params=params, timeout=15)

        if resp.status_code != 200:
            print(f"[{now()}] BMS returned {resp.status_code}")
            return []

        data = resp.json()
        shows = []

        # Navigate BMS response structure
        venue_list = data.get("BookMyShow", {}).get("arrEvents", [])
        if not venue_list:
            # Try alternate structure
            venue_list = data.get("arrShowData", data.get("ShowData", {}).get("arrShowData", []))

        for venue_data in venue_list:
            venue_name = venue_data.get("venueName", venue_data.get("sVenueName", "")).lower()

            # Only care about IMAX venues
            if not any(keyword in venue_name for keyword in IMAX_VENUES):
                continue

            show_dates = venue_data.get("arrShowDetails", venue_data.get("arrShowData", []))
            for day in show_dates:
                show_date = day.get("sDate", day.get("date", ""))
                for show in day.get("arrShowTime", day.get("arrShows", [])):
                    show_time = show.get("sShowTime", show.get("sTime", ""))
                    dimension = show.get("sDimension", show.get("sSubTitle", ""))

                    # Only IMAX dimension
                    if "imax" not in dimension.lower() and "imax" not in venue_name:
                        continue

                    show_id = hashlib.md5(
                        f"{venue_name}{show_date}{show_time}".encode()
                    ).hexdigest()

                    shows.append({
                        "id": show_id,
                        "venue": venue_data.get("venueName", venue_data.get("sVenueName", "")),
                        "date": show_date,
                        "time": show_time,
                        "dimension": dimension,
                    })

        return shows

    except Exception as e:
        print(f"[{now()}] Fetch error: {e}")
        return []


# ── FALLBACK: Scrape BMS page directly ───────────────────────────────────────
def fetch_via_scrape():
    """Fallback: check BMS movie page HTML for IMAX Chennai shows."""
    try:
        url = f"https://in.bookmyshow.com/chennai/movies/project-hail-mary/{MOVIE_EVENT_CODE}"
        resp = requests.get(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }, timeout=15)

        text = resp.text.lower()
        imax_found = "imax" in text

        # Check if any of the Chennai IMAX venues are mentioned with shows
        venues_found = []
        for v in ["pvr palazzo", "inox phoenix market city"]:
            if v in text:
                venues_found.append(v)

        return imax_found, venues_found

    except Exception as e:
        print(f"[{now()}] Scrape error: {e}")
        return False, []


# ── MAIN LOOP ─────────────────────────────────────────────────────────────────
def now():
    return datetime.now().strftime("%H:%M:%S")


def monitor():
    load_state()
    print(f"[{now()}] 🎬 Starting Project Hail Mary IMAX Chennai Monitor")
    send_startup_message()

    check_count = 0

    while True:
        check_count += 1
        print(f"[{now()}] Check #{check_count} — fetching BMS data...")

        # Primary: API
        shows = fetch_imax_shows()
        new_shows = [s for s in shows if s["id"] not in seen_shows]

        if new_shows:
            for show in new_shows:
                msg = (
                    f"🚨 <b>NEW IMAX SHOW FOUND!</b> 🚨\n\n"
                    f"🎬 <b>Project Hail Mary</b>\n"
                    f"🏟 <b>{show['venue']}</b>\n"
                    f"📅 {show['date']}\n"
                    f"🕐 {show['time']}\n"
                    f"📺 {show['dimension']}\n\n"
                    f"👉 <a href='{BOOKING_URL}'>BOOK NOW on BookMyShow</a>\n\n"
                    f"⚡ GO GO GO — seats fill in minutes!"
                )
                send_telegram(msg)
                seen_shows.add(show["id"])
            save_state()

        else:
            # Fallback scrape every 5 checks
            if check_count % 5 == 0:
                imax_found, venues = fetch_via_scrape()
                if imax_found and venues:
                    scrape_id = hashlib.md5(str(venues).encode()).hexdigest()
                    if scrape_id not in seen_shows:
                        msg = (
                            f"🚨 <b>IMAX SHOWS DETECTED (via page scan)!</b>\n\n"
                            f"🎬 <b>Project Hail Mary — Chennai</b>\n"
                            f"🏟 Venues: {', '.join(venues)}\n\n"
                            f"👉 <a href='{BOOKING_URL}'>CHECK & BOOK NOW</a>\n\n"
                            f"⚡ Verify and grab your seats fast!"
                        )
                        send_telegram(msg)
                        seen_shows.add(scrape_id)
                        save_state()
                else:
                    print(f"[{now()}] No IMAX shows yet. Still watching...")

            else:
                print(f"[{now()}] No new shows. Next check in {CHECK_INTERVAL}s")

        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    monitor()
