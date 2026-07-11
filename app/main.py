from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import uuid, os, shutil, subprocess
from pydub import AudioSegment
from pydub.effects import normalize

app = FastAPI(title="Vocal Separator API")

UPLOAD_DIR    = "uploads"
SEPARATED_DIR = "separated"
ALLOWED_EXTS  = {".mp3", ".wav", ".ogg", ".m4a"}

os.makedirs(UPLOAD_DIR,    exist_ok=True)
os.makedirs(SEPARATED_DIR, exist_ok=True)

# In-memory job store  { job_id: { status, vocals_path, no_vocals_path, error } }
jobs: dict[str, dict] = {}


# ── serve the frontend ────────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
def root():
    with open("static/index.html") as f:
        return f.read()


# ── upload + kick off processing ──────────────────────────────────────────────
@app.post("/upload")
async def upload_audio(background_tasks: BackgroundTasks,
                       file: UploadFile = File(...)):

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(400, f"Unsupported format '{ext}'. Use mp3/wav/ogg/m4a.")

    job_id    = str(uuid.uuid4())
    raw_path  = f"{UPLOAD_DIR}/{job_id}{ext}"

    with open(raw_path, "wb") as f_out:
        shutil.copyfileobj(file.file, f_out)

    # Validate duration
    audio    = AudioSegment.from_file(raw_path)
    duration = len(audio) / 1000
    if duration < 5:
        os.remove(raw_path)
        raise HTTPException(400, "Audio too short — minimum 5 seconds.")
    if duration > 350:
        os.remove(raw_path)
        raise HTTPException(400, "Audio too long — maximum ~5 minutes (350 s).")

    jobs[job_id] = {"status": "processing", "vocals": None, "no_vocals": None, "error": None}

    background_tasks.add_task(run_demucs, job_id, raw_path)

    return {"job_id": job_id, "duration_seconds": round(duration, 1)}


# ── poll status ───────────────────────────────────────────────────────────────
@app.get("/status/{job_id}")
def get_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found.")
    return job


# ── download a stem ───────────────────────────────────────────────────────────
@app.get("/download/{job_id}/{stem}")
def download(job_id: str, stem: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found.")
    if job["status"] != "done":
        raise HTTPException(400, "Job not finished yet.")

    if stem == "vocals":
        path = job["vocals"]
    elif stem == "no_vocals":
        path = job["no_vocals"]
    else:
        raise HTTPException(400, "stem must be 'vocals' or 'no_vocals'.")

    if not path or not os.path.exists(path):
        raise HTTPException(404, "File not found on server.")

    filename = f"{stem}_{job_id[:8]}.mp3"
    return FileResponse(path, media_type="audio/mpeg", filename=filename)


# ── background worker ─────────────────────────────────────────────────────────
def run_demucs(job_id: str, raw_path: str):
    try:
        song_folder = f"{SEPARATED_DIR}/{job_id}"
        os.makedirs(song_folder, exist_ok=True)

        # Normalize
        audio = AudioSegment.from_file(raw_path)
        norm  = normalize(audio)
        norm_path = f"{song_folder}/audio.wav"
        norm.export(norm_path, format="wav")

        # Run Demucs
        result = subprocess.run(
            ["demucs", "--two-stems=vocals", "--mp3", "--out", song_folder, norm_path],
            capture_output=True, text=True
        )

        if result.returncode != 0:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"]  = result.stderr[-500:]
            return

        # Locate output files  (demucs puts them under htdemucs/audio/)
        vocals_path    = f"{song_folder}/htdemucs/audio/vocals.mp3"
        no_vocals_path = f"{song_folder}/htdemucs/audio/no_vocals.mp3"

        if not os.path.exists(vocals_path) or not os.path.exists(no_vocals_path):
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"]  = "Demucs output files not found."
            return

        jobs[job_id].update({
            "status":    "done",
            "vocals":    vocals_path,
            "no_vocals": no_vocals_path,
        })

    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"]  = str(e)
    finally:
        # Clean up the original upload
        if os.path.exists(raw_path):
            os.remove(raw_path)
