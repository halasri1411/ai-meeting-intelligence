# main.py

from modules.transcriber import transcribe_audio
from modules.llm_processor import process_meeting_transcript
from modules.task_assigner import assign_tasks
from modules.storage import save_meeting, get_latest_meeting
from modules.email_sender import send_meeting_summary


def process_audio_file(audio_path: str):
    print(f"\n🚀 [MAIN] Processing: {audio_path}")

    # 1. Transcription
    transcript = transcribe_audio(audio_path)
    if not transcript:
        print("❌ Transcription failed")
        return

    # 2. LLM Processing
    result = process_meeting_transcript(transcript)

    # 3. Assign Tasks
    tasks = result.get("tasks", [])
    assigned = assign_tasks(tasks, source="meeting")

    # 4. Save
    meeting_data = {
        "audio_file": audio_path,
        "transcript": transcript,
        "summary": result.get("summary", ""),
        "tasks": assigned
    }

    meeting_id = save_meeting(meeting_data)

    # 5. Email
    send_meeting_summary({**meeting_data, "id": meeting_id})

    print(f"\n✅ Done: {meeting_id}")