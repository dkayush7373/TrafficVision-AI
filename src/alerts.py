import json
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode
from urllib.request import urlopen


def enqueue(db, c, text, key, when):
    for channel in ["telegram", "email"]:
        if getattr(c, channel):
            db.execute(
                "INSERT OR IGNORE INTO outbox VALUES(?,?,?,?,?)",
                (channel, key, text, when, 0),
            )


def send(channel, text, c):
    env = os.environ
    if channel == "telegram":
        body = urlencode({"chat_id": env["TELEGRAM_CHAT"], "text": text}).encode()
        with urlopen(
            "https://api.telegram.org/bot" + env["TELEGRAM_TOKEN"] + "/sendMessage",
            body,
            timeout=c.timeout,
        ) as response:
            if not json.load(response)["ok"]:
                raise RuntimeError("Telegram rejected alert")
    else:
        msg = EmailMessage()
        msg["Subject"] = "Traffic AI · Demo summary"
        msg["From"] = env["SMTP_USER"]
        msg["To"] = env["REPORT_TO"]
        msg.set_content(text)
        with smtplib.SMTP_SSL(
            env["SMTP_HOST"],
            c.smtp_port,
            timeout=c.timeout,
            context=ssl.create_default_context(),
        ) as smtp:
            smtp.login(env["SMTP_USER"], env["SMTP_PASSWORD"])
            smtp.send_message(msg)


def tick(db, c, now, deliver=send):
    day = now.date().isoformat()
    with db:
        if now.hour >= c.report_hour_utc:
            count = db.execute(
                "SELECT COUNT(*) FROM violations WHERE substr(ts,1,10)=?", (day,)
            ).fetchone()[0]
            crossings = db.execute(
                "SELECT COALESCE(SUM(in_count+out_count),0) FROM counts WHERE substr(ts,1,10)=?",
                (day,),
            ).fetchone()[0]
            enqueue(
                db,
                c,
                f"{day} UTC to date · {count} review flags · {crossings} crossings",
                "report-" + day,
                now.timestamp(),
            )
    for channel, key, text in list(
        db.execute(
            "SELECT channel,key,body FROM outbox WHERE sent=0 AND due<=?",
            (now.timestamp(),),
        )
    ):
        if not getattr(c, channel):
            continue
        try:
            deliver(channel, text, c)
        except Exception as error:
            logging.warning(
                "%s failed (%s), retry queued", channel, type(error).__name__
            )
            with db:
                db.execute(
                    "UPDATE outbox SET due=? WHERE channel=? AND key=?",
                    (now.timestamp() + c.retry_seconds, channel, key),
                )
        else:
            with db:
                db.execute(
                    "UPDATE outbox SET sent=1,body='' WHERE channel=? AND key=?",
                    (channel, key),
                )
