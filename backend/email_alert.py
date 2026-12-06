import hashlib
import os
import smtplib
import ssl
from email.message import EmailMessage

from bson import json_util
from pymongo.errors import DuplicateKeyError


SMTP_FIELDS = ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "SMTP_TO")


def smtp_config():
    values = {key: os.environ.get(key, "").strip() for key in SMTP_FIELDS}
    if not all(values.values()):
        return None
    return values


def send_alert_once(log, config, filters, threshold, rate):
    """Claim an alert before SMTP to prevent duplicate sends across sessions."""
    canonical = dict(filters)
    for field in ("airline", "origin"):
        if field in canonical:
            canonical[field] = {"$in": sorted(canonical[field]["$in"])}
    scope = json_util.dumps(
        {"filters": canonical, "threshold": threshold, "recipient": config["SMTP_TO"]},
        sort_keys=True,
    )
    key = hashlib.sha256(scope.encode("utf-8")).hexdigest()
    message = EmailMessage()
    message["From"] = config["SMTP_FROM"]
    message["To"] = config["SMTP_TO"]
    message["Subject"] = "G2-team3 : seuil de retard atteint"
    message.set_content(f"Taux : {rate:.1f} %. Seuil : {threshold} %.\nSélection : {json_util.dumps(filters)}")
    port = int(config["SMTP_PORT"])
    try:
        log.insert_one({"_id": key, "status": "sending"})
    except DuplicateKeyError:
        previous = log.find_one({"_id": key})
        return previous["status"] if previous else "sending"
    try:
        with smtplib.SMTP(config["SMTP_HOST"], port, timeout=10) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(config["SMTP_USER"], config["SMTP_PASSWORD"])
            server.send_message(message)
            log.update_one({"_id": key}, {"$set": {"status": "sent"}})
    except (OSError, smtplib.SMTPException):
        log.update_one({"_id": key, "status": "sending"}, {"$set": {"status": "failed"}})
        raise
    return "sent"
