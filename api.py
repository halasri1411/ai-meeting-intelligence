import os, uuid
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os

load_dotenv()
import shutil

from modules.transcriber import transcribe_audio
from modules.llm_processor import process_meeting_transcript
from modules.storage import (
    create_meeting, update_meeting, save_meeting,
    save_tasks, get_meeting, get_all_meetings,
    init_steps, update_step
)
from modules.task_assigner import assign_tasks
from modules.email_sender import send_meeting_summary

app = FastAPI(title="AI Meeting Intelligence")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def _generate_meeting_id() -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = uuid.uuid4().hex[:6]
    return f"meeting_{ts}_{uid}"

# ── Routes ──────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "AI Meeting Intelligence"}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    return "<html><body><h1>AI Meeting Intelligence API</h1><p>POST /upload to begin.</p></body></html>"

@app.post("/upload")
async def upload_audio(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    meeting_id = _generate_meeting_id()
    safe_name = file.filename.replace(" ", "_")
    audio_path = f"{UPLOAD_DIR}/{meeting_id}_{safe_name}"

    with open(audio_path, "wb") as buf:
        shutil.copyfileobj(file.file, buf)

    create_meeting(meeting_id, audio_path)
    init_steps(meeting_id)
    background_tasks.add_task(process_pipeline, audio_path, meeting_id)

    return {"status": "processing", "meeting_id": meeting_id, "file": safe_name}

@app.get("/status/{meeting_id}")
def get_status(meeting_id: str):
    meeting = get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return {
        "meeting_id": meeting_id,
        "status": meeting["status"],
        "steps": meeting["steps"]
    }

@app.get("/meetings")
def list_meetings():
    return get_all_meetings()

@app.get("/meetings/{meeting_id}")
def get_single_meeting(meeting_id: str):
    meeting = get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting

# ── Pipeline ────────────────────────────────────────────────────

def process_pipeline(audio_path: str, meeting_id: str):
    try:
        # Step 2: Transcribe
        update_step(meeting_id, 2, "in_progress", "Transcribing audio...")
        try:
            transcript = transcribe_audio(audio_path, meeting_id)
            update_step(meeting_id, 2, "done", f"{len(transcript.split())} words transcribed")
        except Exception as e:
            update_step(meeting_id, 2, "failed", str(e))
            update_meeting(meeting_id, status="failed")
            return

        # Step 3: AI Analysis
        update_step(meeting_id, 3, "in_progress", "Extracting tasks and summary...")
        try:
            result = process_meeting_transcript(transcript)
            summary = result.get("summary", "")
            raw_tasks = result.get("tasks", [])
            update_step(meeting_id, 3, "done", f"{len(raw_tasks)} tasks extracted")
        except Exception as e:
            update_step(meeting_id, 3, "failed", str(e))
            update_meeting(meeting_id, status="failed")
            return

        # Step 4: Save
        update_step(meeting_id, 4, "in_progress", "Saving to database...")
        try:
            assigned = assign_tasks(raw_tasks)
            update_meeting(meeting_id, transcript=transcript, summary=summary, status="processed")
            save_tasks(meeting_id, assigned)
            update_step(meeting_id, 4, "done", "Meeting and tasks saved")
        except Exception as e:
            update_step(meeting_id, 4, "failed", str(e))
            return

        # Step 5: Email
        update_step(meeting_id, 5, "in_progress", "Sending emails...")
        try:
            meeting_data = get_meeting(meeting_id)
            send_meeting_summary(meeting_data)
            update_step(meeting_id, 5, "done", "Emails sent")
        except Exception as e:
            update_step(meeting_id, 5, "failed", str(e))

    except Exception as e:
        update_meeting(meeting_id, status="failed")