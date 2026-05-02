import os, time, json, requests
from dotenv import load_dotenv

load_dotenv()

PROVIDER   = os.getenv("TRANSCRIBE_PROVIDER", "whisper")  # "whisper" | "aws"
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET  = os.getenv("S3_BUCKET", "")


# ── Whisper (local) ─────────────────────────────────────────────

def _transcribe_whisper(audio_path: str) -> str:
    try:
        import whisper
    except ImportError:
        raise RuntimeError("Whisper not installed. Run: pip install openai-whisper")

    print(f"[transcriber] Whisper loading model...")
    model      = whisper.load_model("base")
    result     = model.transcribe(audio_path)
    transcript = result["text"].strip()
    print(f"[transcriber] Whisper done — {len(transcript.split())} words")
    return transcript


# ── AWS Transcribe ──────────────────────────────────────────────

def _upload_to_s3(audio_path: str, meeting_id: str) -> str:
    import boto3
    s3      = boto3.client("s3", region_name=AWS_REGION)
    key     = f"audio/{meeting_id}/{os.path.basename(audio_path)}"
    s3.upload_file(audio_path, S3_BUCKET, key)
    return f"s3://{S3_BUCKET}/{key}"


def _transcribe_aws(audio_path: str, meeting_id: str) -> str:
    import boto3
    tc       = boto3.client("transcribe", region_name=AWS_REGION)
    s3_uri   = _upload_to_s3(audio_path, meeting_id)
    safe_id  = meeting_id.replace("_", "-")
    job_name = f"meeting-{safe_id}"

    # Clean up old job if exists
    try:
        tc.delete_transcription_job(TranscriptionJobName=job_name)
        time.sleep(2)
    except Exception:
        pass

    ext      = os.path.splitext(audio_path)[-1].lstrip(".").lower()
    fmt_map  = {"mp3":"mp3","mp4":"mp4","wav":"wav","flac":"flac","ogg":"ogg","m4a":"mp4"}
    tc.start_transcription_job(
        TranscriptionJobName = job_name,
        Media                = {"MediaFileUri": s3_uri},
        MediaFormat          = fmt_map.get(ext, "mp3"),
        LanguageCode         = "en-US"
    )

    # Poll
    for _ in range(60):
        time.sleep(10)
        job    = tc.get_transcription_job(TranscriptionJobName=job_name)["TranscriptionJob"]
        status = job["TranscriptionJobStatus"]
        if status == "COMPLETED":
            url  = job["Transcript"]["TranscriptFileUri"]
            data = requests.get(url, timeout=30).json()
            return data["results"]["transcripts"][0]["transcript"]
        elif status == "FAILED":
            raise RuntimeError(f"AWS Transcribe failed: {job.get('FailureReason')}")

    raise TimeoutError("AWS Transcribe timed out after 600s")


# ── Public interface (called by api.py) ─────────────────────────

def transcribe_audio(audio_path: str, meeting_id: str = None) -> str:
    if not meeting_id:
        import uuid
        meeting_id = uuid.uuid4().hex[:8]

    if PROVIDER == "aws":
        print(f"[transcriber] Using AWS Transcribe")
        return _transcribe_aws(audio_path, meeting_id)
    else:
        print(f"[transcriber] Using Whisper (local)")
        return _transcribe_whisper(audio_path)