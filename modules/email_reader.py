import imaplib
import email
import os
from email.header import decode_header
from dotenv import load_dotenv

load_dotenv()

IMAP_EMAIL = os.getenv("IMAP_EMAIL")
IMAP_PASSWORD = os.getenv("IMAP_PASSWORD")

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993


def decode_mime_header(header_value: str) -> str:
    try:
        decoded_parts = decode_header(header_value)
        result = ""
        for part, charset in decoded_parts:
            if isinstance(part, bytes):
                result += part.decode(charset or "utf-8", errors="replace")
            else:
                result += str(part)
        return result
    except Exception:
        return str(header_value)


def get_email_body(msg) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return part.get_payload(decode=True).decode("utf-8", errors="replace")
    return msg.get_payload(decode=True).decode("utf-8", errors="replace")


def extract_meeting_id(subject: str):
    if "MEETING_ID:" in subject:
        return subject.split("MEETING_ID:")[1].split("|")[0].strip()
    return None


def read_latest_email() -> dict:
    try:
        mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
        mail.login(IMAP_EMAIL, IMAP_PASSWORD)
        mail.select("INBOX")

        status, messages = mail.search(None, "UNSEEN")

        if not messages[0]:
            mail.logout()
            return {}

        email_ids = messages[0].split()
        latest_email_id = email_ids[-1]

        status, msg_data = mail.fetch(latest_email_id, "(RFC822)")
        raw_email = msg_data[0][1]
        msg = email.message_from_bytes(raw_email)

        subject = decode_mime_header(msg.get("Subject", ""))
        sender = decode_mime_header(msg.get("From", ""))
        body = get_email_body(msg)

        meeting_id = extract_meeting_id(subject)

        mail.store(latest_email_id, '+FLAGS', '\\Seen')
        mail.logout()

        return {
            "subject": subject,
            "sender": sender,
            "body": body,
            "meeting_id": meeting_id
        }

    except Exception as e:
        print("❌ Email error:", e)
        return {}