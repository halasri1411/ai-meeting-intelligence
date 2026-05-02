import os, boto3
from dotenv import load_dotenv
from collections import defaultdict

load_dotenv()

AWS_REGION    = os.getenv("AWS_REGION", "us-east-1")
MANAGER_EMAIL = os.getenv("MANAGER_EMAIL")
FROM_EMAIL    = os.getenv("FROM_EMAIL")       # Must be SES-verified

ses = boto3.client("ses", region_name=AWS_REGION)

PRIORITY_COLORS = {
    "High":   "#e74c3c",
    "Medium": "#f39c12",
    "Low":    "#27ae60"
}


def _priority_badge(priority: str) -> str:
    color = PRIORITY_COLORS.get(priority, "#95a5a6")
    return (
        f'<span style="background:{color};color:white;padding:2px 8px;'
        f'border-radius:3px;font-size:12px;font-weight:bold;">{priority}</span>'
    )


def _task_row(task: dict) -> str:
    deadline = task.get("deadline") or "No deadline"
    badge    = _priority_badge(task.get("priority", "Medium"))
    return f"""
    <tr style="border-bottom:1px solid #eee;">
      <td style="padding:8px;">{task.get('task','')}</td>
      <td style="padding:8px;">{task.get('owner','Unassigned')}</td>
      <td style="padding:8px;">{deadline}</td>
      <td style="padding:8px;">{badge}</td>
    </tr>"""


def _build_manager_html(meeting: dict) -> str:
    tasks     = meeting.get("tasks", [])
    task_rows = "".join(_task_row(t) for t in tasks)
    meeting_id = meeting.get("id", "N/A")
    summary    = meeting.get("summary", "No summary available.")
    total      = len(tasks)
    high       = sum(1 for t in tasks if t.get("priority") == "High")

    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:700px;margin:auto;">
      <div style="background:#2c3e50;color:white;padding:20px;border-radius:8px 8px 0 0;">
        <h1 style="margin:0;">📋 Meeting Intelligence Report</h1>
        <p style="margin:5px 0 0;opacity:0.8;">Meeting ID: {meeting_id}</p>
      </div>

      <div style="padding:20px;background:#f9f9f9;">
        <h2>Summary</h2>
        <p style="background:white;padding:15px;border-left:4px solid #2c3e50;border-radius:4px;">
          {summary}
        </p>

        <h2>Action Items — {total} tasks ({high} High Priority)</h2>
        <table style="width:100%;border-collapse:collapse;background:white;">
          <thead style="background:#2c3e50;color:white;">
            <tr>
              <th style="padding:10px;text-align:left;">Task</th>
              <th style="padding:10px;text-align:left;">Owner</th>
              <th style="padding:10px;text-align:left;">Deadline</th>
              <th style="padding:10px;text-align:left;">Priority</th>
            </tr>
          </thead>
          <tbody>{task_rows}</tbody>
        </table>

        <p style="margin-top:20px;color:#666;font-size:13px;">
          Reply to this email with new instructions and they will be automatically
          captured. Use subject line: <strong>MEETING_ID:{meeting_id}|Re: Meeting Report</strong>
        </p>
      </div>
    </body></html>
    """


def _build_member_html(member_name: str, tasks: list[dict], meeting: dict) -> str:
    task_rows  = "".join(_task_row(t) for t in tasks)
    meeting_id = meeting.get("id", "N/A")
    summary    = meeting.get("summary", "")

    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:700px;margin:auto;">
      <div style="background:#27ae60;color:white;padding:20px;border-radius:8px 8px 0 0;">
        <h1 style="margin:0;">✅ Your Action Items</h1>
        <p style="margin:5px 0 0;opacity:0.8;">Hi {member_name} — from meeting {meeting_id}</p>
      </div>

      <div style="padding:20px;background:#f9f9f9;">
        <h2>Meeting Context</h2>
        <p style="background:white;padding:15px;border-left:4px solid #27ae60;border-radius:4px;">
          {summary}
        </p>

        <h2>Your Tasks ({len(tasks)})</h2>
        <table style="width:100%;border-collapse:collapse;background:white;">
          <thead style="background:#27ae60;color:white;">
            <tr>
              <th style="padding:10px;text-align:left;">Task</th>
              <th style="padding:10px;text-align:left;">Owner</th>
              <th style="padding:10px;text-align:left;">Deadline</th>
              <th style="padding:10px;text-align:left;">Priority</th>
            </tr>
          </thead>
          <tbody>{task_rows}</tbody>
        </table>
      </div>
    </body></html>
    """


def _send_email(to: str, subject: str, html_body: str) -> None:
    ses.send_email(
        Source      = FROM_EMAIL,
        Destination = {"ToAddresses": [to]},
        Message     = {
            "Subject": {"Data": subject, "Charset": "UTF-8"},
            "Body":    {"Html": {"Data": html_body, "Charset": "UTF-8"}}
        }
    )


def send_meeting_summary(meeting: dict) -> None:
    meeting_id = meeting.get("id", "unknown")
    tasks      = meeting.get("tasks", [])

    # ── 1. Manager email — full report ──────────────────────────
    manager_html    = _build_manager_html(meeting)
    manager_subject = f"MEETING_ID:{meeting_id}|Meeting Intelligence Report"
    _send_email(MANAGER_EMAIL, manager_subject, manager_html)

    # ── 2. Per-member emails ─────────────────────────────────────
    # Group tasks by owner
    member_tasks = defaultdict(list)
    for task in tasks:
        owner = task.get("owner", "Unassigned")
        if owner and owner.lower() != "unassigned":
            member_tasks[owner].append(task)

    # Look up email from env: MEMBER_EMAIL_FIRSTNAME_LASTNAME or MEMBER_EMAILS map
    # Convention: set env vars like MEMBER_EMAIL_JOHN_DOE=john@company.com
    for owner, owner_tasks in member_tasks.items():
        env_key   = "MEMBER_EMAIL_" + owner.upper().replace(" ", "_")
        member_email = os.getenv(env_key)

        if not member_email:
            print(f"[email_sender] No email for '{owner}' (set {env_key} in .env) — skipping")
            continue

        member_html    = _build_member_html(owner, owner_tasks, meeting)
        member_subject = f"Your action items from meeting {meeting_id}"
        _send_email(member_email, member_subject, member_html)
        print(f"[email_sender] Sent {len(owner_tasks)} tasks to {owner} <{member_email}>")