# Project Hail Mary IMAX Chennai Monitor

Monitors BookMyShow every 2 minutes and sends a Telegram alert the moment
a new IMAX show appears in Chennai.

## Files
- monitor.py       — main script
- requirements.txt — dependencies
- Procfile         — tells Railway how to run it

## Deploy on Railway (free, always-on)

### Step 1 — Push to GitHub
1. Create a new repo on github.com (name it anything, e.g. `imax-monitor`)
2. Upload all 3 files: monitor.py, requirements.txt, Procfile

### Step 2 — Deploy on Railway
1. Go to https://railway.app and sign up with GitHub
2. Click "New Project" → "Deploy from GitHub repo"
3. Select your `imax-monitor` repo
4. Railway auto-detects Python + Procfile → click Deploy

### Step 3 — That's it!
- Railway runs it 24/7 for free (500 hours/month on free plan)
- You'll get a Telegram message confirming it's live
- Every new IMAX show = instant Telegram alert on your phone

## How it works
1. Hits the BookMyShow internal API every 2 minutes
2. Filters only IMAX venues in Chennai (PVR Palazzo, Inox Phoenix Market City)
3. Hashes each show to avoid duplicate alerts
4. Falls back to page scraping every 10 minutes as a backup check
5. Sends Telegram message with venue, date, time + direct booking link
