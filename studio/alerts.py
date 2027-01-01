"""Email alerts. Each subject is sent at most once a day."""
import os
import smtplib
from email.message import EmailMessage

from .store import now


def configured():
    return all(os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "ALERT_EMAIL"))


def send(store, key, subject, body, level="warning"):
    day = now().strftime("%Y-%m-%d")
    if store.get(f"alert:{key}") == day:
        return False
    store.log("system", "Alerts", subject, level)
    if configured():
        m = EmailMessage()
        m["Subject"], m["From"], m["To"] = f"[Studio] {subject}", os.environ["SMTP_USER"], os.environ["ALERT_EMAIL"]
        m.set_content(body)
        try:
            with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", 587)), timeout=30) as s:
                s.starttls()
                s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
                s.send_message(m)
        except (OSError, smtplib.SMTPException) as e:
            store.log("system", "Alerts", f"email could not be sent: {e}", "error")
            return False
    store.set(f"alert:{key}", day)
    return True
