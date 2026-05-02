# AI Meeting Intelligence & Action Automation System

## What This System Does

1. You upload a `.wav` meeting recording
2. It converts speech → text (transcription)
3. AI extracts a summary + action items with owners/deadlines
4. It emails the summary to your manager
5. When the manager replies, you call an API
6. AI reads the reply and extracts new tasks
7. Tasks are assigned (printed / simulation)

---

## Folder Structure

```
meeting-intelligence/
├── main.py                  # FastAPI server (all endpoints)
├── test_pipeline.py         # Test without audio file
├── requirements.txt         # Python dependencies
├── .env.example             # Template for your credentials
├── .env                     # YOUR credentials (create this!)
├── modules/
│   ├── __init__.py
│   ├── transcriber.py       # Audio → Text
│   ├── llm_processor.py     # LLM API calls
│   ├── storage.py           # JSON file storage
│   ├── email_sender.py      # Send emails via Gmail
│   ├── email_reader.py      # Read emails via Gmail IMAP
│   └── task_assigner.py     # Assign tasks (simulation)
├── data/
│   └── meetings.json        # Auto-created, stores all meetings
└── uploads/                 # Audio files stored here
```

---

## STEP 1: Install Python

Make sure Python 3.10+ is installed:
```bash
python --version
```

---

## STEP 2: Create Virtual Environment

```bash
# Go to project folder
cd meeting-intelligence

# Create virtual environment
python -m venv venv

# Activate it
# On Windows:
venv\Scripts\activate
# On Mac/Linux:
source venv/bin/activate
```

---

## STEP 3: Install Dependencies

```bash
pip install -r requirements.txt
```

On Linux, you may also need:
```bash
sudo apt-get install flac
```

---

## STEP 4: Set Up Credentials

Copy the template:
```bash
cp .env.example .env
```

Then open `.env` and fill in:

### Get OpenRouter API Key (Free LLM):
1. Go to https://openrouter.ai
2. Sign up → Click "Keys" → Create API Key
3. Paste it as `OPENROUTER_API_KEY=sk-or-...`

### Get Gmail App Password:
1. Go to your Google Account
2. Security → 2-Step Verification (enable if not on)
3. App Passwords → Select "Mail" → Generate
4. Copy the 16-character password
5. Paste as `SMTP_PASSWORD=xxxx xxxx xxxx xxxx`

### Enable Gmail IMAP:
1. Gmail → Settings (gear icon) → See all settings
2. Forwarding and POP/IMAP tab
3. Enable IMAP → Save

---

## STEP 5: Test Without Audio (Recommended First)

```bash
python test_pipeline.py
```

Expected output:
- LLM summary of the sample meeting
- 4-5 tasks extracted with owners and deadlines
- Task assignment report printed to console

---

## STEP 6: Start the Server

```bash
python main.py
```

You'll see:
```
🚀 STARTING AI MEETING INTELLIGENCE SYSTEM
📍 Server: http://localhost:8000
📖 API Docs: http://localhost:8000/docs
```

Open http://localhost:8000/docs to see interactive API documentation.

---

## STEP 7: Upload a .wav File

```bash
curl -X POST http://localhost:8000/process-audio \
     -F "audio_file=@/path/to/your/meeting.wav"
```

Or use the Swagger UI at http://localhost:8000/docs → click `/process-audio` → Try it out

Expected response:
```json
{
  "status": "success",
  "meeting_id": "meeting_20240615_143022",
  "transcript": "Good morning everyone...",
  "summary": "The team discussed Q3 product milestones...",
  "tasks": [
    {
      "task": "Fix iOS login bug",
      "owner": "John",
      "deadline": "Wednesday",
      "priority": "High",
      "status": "assigned"
    }
  ],
  "email_sent": true
}
```

---

## STEP 8: Reply via Gmail

The manager opens the email and replies with instructions like:
> "John, also review the security audit by Thursday. Sarah, schedule QA testing."

---

## STEP 9: Process the Reply

```bash
curl -X POST http://localhost:8000/process-reply
```

Expected response:
```json
{
  "status": "success",
  "email_subject": "Re: Meeting Summary - June 15, 2024",
  "tasks_extracted": 3,
  "tasks": [
    {
      "task": "Review security audit findings",
      "owner": "John",
      "deadline": "Thursday",
      "priority": "High"
    }
  ]
}
```

---

## STEP 10: View All Meetings

```bash
curl http://localhost:8000/meetings
```

---

## Common Errors & Fixes

### Error: "Speech could not be understood"
- Use a clearer recording
- Reduce background noise
- Try speaking closer to the microphone

### Error: SMTP Authentication failed
- You must use an **App Password**, not your Gmail password
- Make sure 2-Step Verification is ON first

### Error: IMAP connection failed
- Enable IMAP in Gmail settings (Settings → Forwarding and POP/IMAP)

### Error: OpenRouter API key invalid
- Check https://openrouter.ai/keys
- Make sure the key starts with `sk-or-`

### Error: Module not found
- Make sure your virtual environment is activated
- Run `pip install -r requirements.txt` again

---

## Sample Outputs

### Transcript (from audio):
```
Good morning everyone. We need the iOS bug fixed by Wednesday.
John will handle it. Sarah will update the docs by Thursday.
```

### LLM Output (JSON):
```json
{
  "summary": "Team discussed mobile app launch blockers. iOS bug and documentation are critical path items.",
  "tasks": [
    {"task": "Fix iOS login bug", "owner": "John", "deadline": "Wednesday", "priority": "High"},
    {"task": "Update API documentation", "owner": "Sarah", "deadline": "Thursday", "priority": "Medium"}
  ]
}
```

### Task Assignment Output (console):
```
===========================================================
  TASK ASSIGNMENT REPORT — 2024-06-15 14:30:22
  Source: MEETING_AUDIO
===========================================================

  Task #1
  🔴 Priority : High
  📌 Task     : Fix iOS login bug
  👤 Assigned : John
  📅 Deadline : Wednesday
  📡 Status   : [SIMULATED] Notification sent to John

  Task #2
  🟡 Priority : Medium
  📌 Task     : Update API documentation
  👤 Assigned : Sarah
  📅 Deadline : Thursday
  📡 Status   : [SIMULATED] Notification sent to Sarah

===========================================================
  ✅ 2/2 tasks assigned successfully.
===========================================================
```