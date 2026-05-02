# modules/task_assigner.py
# ============================================================
# TASK ASSIGNMENT MODULE
# Simulates assigning tasks to team members
# In production, this would connect to Jira/Asana/Slack
# ============================================================

from datetime import datetime


def assign_tasks(tasks: list, source: str = "meeting") -> list:
    """
    Simulates assigning tasks to team members.
    Prints a formatted assignment report and returns enriched task list.

    Args:
        tasks: List of task dictionaries
        source: Where the tasks came from ("meeting" or "manager_reply")

    Returns:
        List of tasks with assignment metadata added
    """
    print(f"\n🎯 [TASK ASSIGNER] Processing {len(tasks)} tasks from: {source}")
    print("=" * 65)
    print(f"  TASK ASSIGNMENT REPORT — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Source: {source.upper()}")
    print("=" * 65)

    if not tasks:
        print("  ⚠️  No tasks to assign.")
        return []

    assigned_tasks = []

    for i, task in enumerate(tasks, 1):
        task_name = task.get("task", "Unnamed task")
        owner = task.get("owner", "Team")
        deadline = task.get("deadline", "TBD")
        priority = task.get("priority", "Medium")

        # Priority emoji mapping
        priority_emoji = {
            "High": "🔴",
            "Medium": "🟡",
            "Low": "🟢"
        }.get(priority, "⚪")

        print(f"\n  Task #{i}")
        print(f"  {priority_emoji} Priority : {priority}")
        print(f"  📌 Task     : {task_name}")
        print(f"  👤 Assigned : {owner}")
        print(f"  📅 Deadline : {deadline}")
        print(f"  📡 Status   : [SIMULATED] Notification sent to {owner}")

        # In a real system, here you'd call:
        # - Jira API to create a ticket
        # - Slack API to DM the owner
        # - Asana API to create a task
        # - Email to the owner

        # Add assignment metadata to the task
        enriched_task = {
            **task,
            "status": "assigned",
            "assigned_at": datetime.now().isoformat(),
            "assigned_by": "AI Meeting Intelligence System",
            "notification_sent": True
        }
        assigned_tasks.append(enriched_task)

    print("\n" + "=" * 65)
    print(f"  ✅ {len(assigned_tasks)}/{len(tasks)} tasks assigned successfully.")
    print(f"  💡 In production: tasks would be created in Jira/Asana/Slack")
    print("=" * 65)

    return assigned_tasks