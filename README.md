# Vocal Separator — Setup & Run

## What it does
Upload any song → Demucs splits it into:
- `vocals.mp3` — isolated voice
- `no_vocals.mp3` — instrumental / karaoke

---

## Requirements
- Python 3.9+
- ffmpeg installed on your system

### Install ffmpeg (if not already)
**Ubuntu/Debian:**
```bash
sudo apt install ffmpeg
```
**Mac:**
```bash
brew install ffmpeg
```
**Windows:**
Download from https://ffmpeg.org/download.html and add to PATH.

---

## Setup

```bash
# 1. Clone / copy the project
cd choreo_api

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the server
cd app
uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## Open in browser / phone

- **On your computer:** http://localhost:8000
- **On your phone (same WiFi):** http://<your-computer-ip>:8000

To find your IP:
- Mac/Linux: `ifconfig | grep inet`
- Windows: `ipconfig`

---

## Folder structure
```
choreo_api/
├── app/
│   ├── main.py          ← FastAPI server
│   ├── static/
│   │   └── index.html   ← Web UI
│   ├── uploads/         ← temp uploaded files (auto-created)
│   └── separated/       ← Demucs output (auto-created)
├── requirements.txt
└── README.md
```

---

## Notes
- Demucs takes **1–3 minutes** per song (CPU). GPU makes it much faster.
- Songs are deleted from uploads immediately after processing.
- Separated stems stay in `separated/` until you clear them manually.
