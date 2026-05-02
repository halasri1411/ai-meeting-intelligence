import time
from modules.email_reader import read_latest_email
from modules.llm_processor import process_manager_reply
from modules.task_assigner import assign_tasks
from modules.storage import get_latest_meeting, save_tasks_from_reply


def start_email_listener(poll_interval=20):
    print("\n🔄 Email listener started...")

    while True:
        try:
            print("\n⏳ Checking emails...")

            email_data = read_latest_email()

            if email_data:
                print("📩 New reply detected!")

                reply_body = email_data.get("body", "")
                meeting_id = email_data.get("meeting_id")

                if not meeting_id:
                    latest = get_latest_meeting()
                    meeting_id = latest.get("id", "unknown")

                extracted = process_manager_reply(reply_body)
                tasks = extracted.get("tasks", [])

                assigned = assign_tasks(tasks, source="auto_reply")

                save_tasks_from_reply(meeting_id, assigned)

                print("✅ Reply processed successfully")

            else:
                print("📭 No new emails")

        except Exception as e:
            print("❌ Workflow error:", e)

        time.sleep(poll_interval)