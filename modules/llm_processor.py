import os, json, re, time, requests
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

PROVIDER         = os.getenv("LLM_PROVIDER", "openrouter")  # openrouter | rules | bedrock
TODAY            = datetime.now().strftime("%Y-%m-%d")
OPENROUTER_KEY   = os.getenv("OPENROUTER_API_KEY", "")
AWS_REGION       = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL    = "anthropic.claude-haiku-20240307-v1:0"

EXTRACT_PROMPT = f"""You are a meeting analyst. Today's date is {TODAY}.

Analyze the transcript and return ONLY valid JSON — no explanation, no markdown.

Format:
{{
  "summary": "2-3 sentence summary of the meeting",
  "tasks": [
    {{
      "task": "Verb-first action (e.g. Send proposal to client)",
      "owner": "Full name or Unassigned",
      "deadline": "YYYY-MM-DD or null",
      "priority": "High or Medium or Low"
    }}
  ]
}}

Rules:
- Deadline must be YYYY-MM-DD or null, never relative
- Priority is High if urgent/within 3 days, Low if vague
- Extract ALL action items even implicit ones

TRANSCRIPT:
"""

REPLY_PROMPT = f"""You are a task extractor. Today's date is {TODAY}.

Extract tasks from this manager reply email.
Return ONLY valid JSON — no explanation, no markdown.

Format:
{{
  "tasks": [
    {{
      "task": "Verb-first action",
      "owner": "Person or Unassigned",
      "deadline": "YYYY-MM-DD or null",
      "priority": "High or Medium or Low"
    }}
  ]
}}

EMAIL:
"""


# ── JSON parser (shared) ────────────────────────────────────────

def _parse_json(raw: str) -> dict:
    cleaned = re.sub(r"```(?:json)?|```", "", raw).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError(f"Could not parse response as JSON:\n{raw[:300]}")


# ── Provider: OpenRouter ────────────────────────────────────────

def _call_openrouter(prompt: str, content: str) -> str:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "openai/gpt-3.5-turbo",
        "messages": [{"role": "user", "content": prompt + content}],
        "temperature": 0.1
    }
    for attempt in range(3):
        try:
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers, json=payload, timeout=30
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


# ── Provider: Bedrock ───────────────────────────────────────────

def _call_bedrock(prompt: str, content: str) -> str:
    import boto3
    bedrock = boto3.client("bedrock-runtime", region_name=AWS_REGION)
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 1500,
        "temperature": 0.1,
        "messages": [{"role": "user", "content": prompt + content}]
    }
    response = bedrock.invoke_model(
        modelId=BEDROCK_MODEL,
        body=json.dumps(body),
        contentType="application/json",
        accept="application/json"
    )
    result = json.loads(response["body"].read())
    return result["content"][0]["text"].strip()


# ── Provider: Rules (zero dependencies) ────────────────────────

_ACTION_VERBS = [
    "send", "submit", "complete", "finish", "write", "prepare", "create",
    "update", "review", "schedule", "book", "arrange", "follow up", "check",
    "confirm", "share", "present", "discuss", "call", "email", "fix",
    "resolve", "implement", "deploy", "test", "draft", "coordinate", "meet"
]

_PRIORITY_HIGH   = ["urgent", "asap", "immediately", "critical", "today", "emergency", "must"]
_PRIORITY_LOW    = ["eventually", "someday", "whenever", "if possible", "optional", "maybe"]

_DEADLINE_WORDS  = {
    "today":     0, "tonight":    0,
    "tomorrow":  1,
    "monday": None, "tuesday": None, "wednesday": None,
    "thursday": None, "friday": None, "saturday": None, "sunday": None,
}

_NAME_PATTERNS   = re.compile(
    r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b'   # "John Smith" style
)


def _extract_deadline(sentence: str) -> str | None:
    lower = sentence.lower()
    for word, delta in _DEADLINE_WORDS.items():
        if word in lower:
            if delta is not None:
                return (datetime.now() + timedelta(days=delta)).strftime("%Y-%m-%d")
    # Look for explicit dates: "by May 15", "June 3rd", "15th"
    date_match = re.search(
        r'\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?\b',
        lower
    )
    if date_match:
        try:
            parsed = datetime.strptime(
                date_match.group().replace(".", "").strip(), "%b %d"
            ).replace(year=datetime.now().year)
            return parsed.strftime("%Y-%m-%d")
        except Exception:
            pass
    return None


def _extract_priority(sentence: str) -> str:
    lower = sentence.lower()
    if any(w in lower for w in _PRIORITY_HIGH):
        return "High"
    if any(w in lower for w in _PRIORITY_LOW):
        return "Low"
    deadline = _extract_deadline(sentence)
    if deadline:
        delta = (datetime.strptime(deadline, "%Y-%m-%d") - datetime.now()).days
        if delta <= 2:
            return "High"
    return "Medium"


def _extract_owner(sentence: str, prev_sentence: str = "") -> str:
    # Try current sentence first, then previous for context
    for text in [sentence, prev_sentence]:
        names = _NAME_PATTERNS.findall(text)
        if names:
            return names[0]
    return "Unassigned"


def _rules_extract(transcript: str) -> dict:
    sentences = re.split(r'(?<=[.!?])\s+', transcript.strip())
    tasks     = []

    for i, sentence in enumerate(sentences):
        lower = sentence.lower()
        if any(verb in lower for verb in _ACTION_VERBS):
            prev = sentences[i - 1] if i > 0 else ""
            task_text = sentence.strip()
            if len(task_text) < 10:
                continue
            # Clean up task text — capitalize first word as verb
            task_text = task_text[0].upper() + task_text[1:]
            tasks.append({
                "task":     task_text,
                "owner":    _extract_owner(sentence, prev),
                "deadline": _extract_deadline(sentence),
                "priority": _extract_priority(sentence)
            })

    # Deduplicate near-identical tasks
    seen   = []
    unique = []
    for t in tasks:
        key = t["task"][:40].lower()
        if key not in seen:
            seen.append(key)
            unique.append(t)

    # Build a simple summary from first 3 sentences
    summary_sentences = [s.strip() for s in sentences[:3] if len(s.strip()) > 20]
    summary = " ".join(summary_sentences[:2]) if summary_sentences else "Meeting transcript processed."

    return {"summary": summary, "tasks": unique}


def _rules_extract_reply(reply: str) -> dict:
    return {"tasks": _rules_extract(reply)["tasks"]}


# ── Router ──────────────────────────────────────────────────────

def _call_llm(prompt: str, content: str) -> str:
    if PROVIDER == "bedrock":
        return _call_bedrock(prompt, content)
    elif PROVIDER == "openrouter":
        return _call_openrouter(prompt, content)
    else:
        raise ValueError(f"Unknown provider: {PROVIDER}")


# ── Public interface ────────────────────────────────────────────

def process_meeting_transcript(transcript: str) -> dict:
    if PROVIDER == "rules":
        print("[llm] Using rule-based extraction")
        return _rules_extract(transcript)

    print(f"[llm] Using {PROVIDER}")
    raw  = _call_llm(EXTRACT_PROMPT, transcript)
    data = _parse_json(raw)
    return {
        "summary": data.get("summary", ""),
        "tasks":   data.get("tasks", [])
    }


def process_manager_reply(reply_body: str) -> list[dict]:
    if PROVIDER == "rules":
        return _rules_extract_reply(reply_body)["tasks"]

    raw  = _call_llm(REPLY_PROMPT, reply_body)
    data = _parse_json(raw)
    return data.get("tasks", [])