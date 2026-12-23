"""Single scheduled pass. Preview counts by default. No notice content leaves the app."""
import argparse
import json
import os
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from zoneinfo import ZoneInfo

import httpx

from app import circulars, database_config, reminders

INDIA = ZoneInfo("Asia/Kolkata")


def deliver(channel, destination):
    if channel == "email":
        message = EmailMessage()
        message["Subject"] = "Tomorrow's school reminders"
        message["From"] = os.environ["SCHOOL_SMTP_FROM"]
        message["To"] = destination
        message.set_content("Open your School Assistant daily briefing to check tomorrow’s reminders.")
        with smtplib.SMTP_SSL(os.environ["SCHOOL_SMTP_HOST"], 465, timeout=15,
                              context=ssl.create_default_context()) as smtp:
            smtp.login(os.environ["SCHOOL_SMTP_USER"], os.environ["SCHOOL_SMTP_PASSWORD"])
            smtp.send_message(message)
    elif channel == "whatsapp":
        version = os.environ["SCHOOL_WA_VERSION"]
        sender = os.environ["SCHOOL_WA_PHONE_ID"]
        if not re.fullmatch(r"v[0-9]+\.[0-9]+", version) or not re.fullmatch(r"[0-9]+", sender):
            raise ValueError("Invalid WhatsApp configuration")
        body = {"messaging_product": "whatsapp", "to": destination, "type": "template",
                "template": {"name": os.environ["SCHOOL_WA_TEMPLATE"],
                             "language": {"code": os.environ["SCHOOL_WA_LANGUAGE"]}}}
        response = httpx.post(f"https://graph.facebook.com/{version}/{sender}/messages",
                              headers={"Authorization": "Bearer " + os.environ["SCHOOL_WA_TOKEN"]},
                              json=body, trust_env=False, timeout=15)
        response.raise_for_status()
        if not response.json().get("messages"):
            raise ValueError("Missing provider confirmation")


def run(db, now, contacts, send=None):
    # Destinations come only from a separately verified operator directory.
    if not circulars.enabled(postgres=database_config.backend() == "postgres"):
        raise RuntimeError("Requires a local family pilot")
    local = now.astimezone(INDIA)
    today = local.date()
    totals = dict(eligible=0, unavailable=0, accepted=0, uncertain=0)
    with db() as c:
        accounts = c.execute("SELECT school,parent FROM reminder_preferences").fetchall()
    for account in accounts:
        key = (account["school"], account["parent"])
        for channel in ("email", "whatsapp"):
            with db() as c:
                row = c.execute("""SELECT p.settings FROM reminder_preferences p
                    JOIN parent_accounts a ON a.id=p.parent AND a.school_id=p.school
                    JOIN schools s ON s.id=p.school
                    WHERE p.school=? AND p.parent=? AND a.enabled=TRUE AND s.active=TRUE""", key).fetchone()
                if not row:
                    continue
                prefs = reminders.Preferences.model_validate_json(row["settings"])
                if not getattr(prefs, channel) or not prefs.hour <= local.hour < 21:
                    continue
                if not reminders.upcoming(c, *key, prefs, today):
                    continue
                attempt = (*key, today.isoformat(), channel)
                if c.execute("""SELECT 1 FROM reminder_attempts WHERE school=? AND parent=?
                        AND school_day=? AND channel=?""", attempt).fetchone():
                    continue
                totals["eligible"] += 1
                address = contacts.get(f"{key[0]}:{key[1]}", {}).get(channel, "")
                pattern = r"[^\s<>,;@]+@[^\s<>,;@]+" if channel == "email" else r"[1-9][0-9]{7,14}"
                if not isinstance(address, str) or not re.fullmatch(pattern, address):
                    totals["unavailable"] += 1
                    continue
                if send is None:
                    continue
                claimed = c.execute("""INSERT INTO reminder_attempts(school,parent,school_day,channel,outcome)
                    VALUES(?,?,?,?,'claimed') ON CONFLICT DO NOTHING RETURNING channel""", attempt).fetchone()
                if not claimed:
                    continue
            # Commit the unique claim before contacting a provider. A timeout may
            # have succeeded remotely, so never retry an uncertain delivery blindly.
            try:
                send(channel, address)
                outcome = "accepted"
            except Exception:
                outcome = "uncertain"
            totals[outcome] += 1
            with db() as c:
                c.execute("""UPDATE reminder_attempts SET outcome=? WHERE school=? AND parent=?
                    AND school_day=? AND channel=?""", (outcome, *attempt))
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send", action="store_true")
    args = parser.parse_args()
    if args.send and os.getenv("SCHOOL_REMINDER_DELIVERY") != "1":
        parser.error("External delivery is disabled")
    from app import main
    directory = json.loads(os.getenv("SCHOOL_VERIFIED_REMINDER_CONTACTS", "{}"))
    print(run(main.db, datetime.now(INDIA), directory, deliver if args.send else None))
