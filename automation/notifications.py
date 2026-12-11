"""
AutoCare Intelligence — Multi-Channel Notification Delivery Module.

Supports:
1. Email via configurable SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`)
2. Slack incoming webhook (`SLACK_WEBHOOK_URL`)
3. Microsoft Teams incoming webhook (`TEAMS_WEBHOOK_URL`)

Logs every delivery attempt to `notification_logs` in the database and handles
unconfigured credentials gracefully without crashing workflows.
"""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, List

import httpx

from backend.app.config import get_settings
from backend.app.database import SessionLocal
from backend.app.models import NotificationLog

logger = logging.getLogger("autocare.notifications")


def send_email_notification(subject: str, body: str, alert_id: str | None = None) -> Dict[str, Any]:
    settings = get_settings()
    recipients = [r.strip() for r in settings.ALERT_EMAIL_RECIPIENTS.split(",") if r.strip()]
    if not settings.SMTP_HOST:
        return {
            "channel": "email",
            "recipient": ",".join(recipients),
            "status": "SKIPPED_NOT_CONFIGURED",
            "detail": "SMTP_HOST is not configured in environment.",
        }

    msg = EmailMessage()
    msg["Subject"] = f"[AutoCare Intelligence] {subject}"
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = ", ".join(recipients)
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                server.starttls()
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return {"channel": "email", "recipient": ",".join(recipients), "status": "SENT", "detail": "Delivered via SMTP"}
    except Exception as exc:
        logger.warning("SMTP delivery failed: %s", exc)
        return {"channel": "email", "recipient": ",".join(recipients), "status": "FAILED", "detail": str(exc)}


def send_slack_notification(title: str, message: str, severity: str = "High") -> Dict[str, Any]:
    settings = get_settings()
    if not settings.SLACK_WEBHOOK_URL:
        return {
            "channel": "slack",
            "recipient": "slack-webhook",
            "status": "SKIPPED_NOT_CONFIGURED",
            "detail": "SLACK_WEBHOOK_URL is not configured in environment.",
        }

    payload = {
        "text": f"*[{severity.upper()}] {title}*\n{message}",
    }
    try:
        resp = httpx.post(settings.SLACK_WEBHOOK_URL, json=payload, timeout=8.0)
        resp.raise_for_status()
        return {"channel": "slack", "recipient": "slack-webhook", "status": "SENT", "detail": f"HTTP {resp.status_code}"}
    except Exception as exc:
        logger.warning("Slack webhook delivery failed: %s", exc)
        return {"channel": "slack", "recipient": "slack-webhook", "status": "FAILED", "detail": str(exc)}


def send_teams_notification(title: str, message: str, severity: str = "High") -> Dict[str, Any]:
    settings = get_settings()
    if not settings.TEAMS_WEBHOOK_URL:
        return {
            "channel": "teams",
            "recipient": "teams-webhook",
            "status": "SKIPPED_NOT_CONFIGURED",
            "detail": "TEAMS_WEBHOOK_URL is not configured in environment.",
        }

    payload = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "summary": title,
        "themeColor": "DC2626" if severity == "Critical" else "F59E0B",
        "title": f"[{severity}] {title}",
        "text": message,
    }
    try:
        resp = httpx.post(settings.TEAMS_WEBHOOK_URL, json=payload, timeout=8.0)
        resp.raise_for_status()
        return {"channel": "teams", "recipient": "teams-webhook", "status": "SENT", "detail": f"HTTP {resp.status_code}"}
    except Exception as exc:
        logger.warning("Teams webhook delivery failed: %s", exc)
        return {"channel": "teams", "recipient": "teams-webhook", "status": "FAILED", "detail": str(exc)}


def send_all_notifications(
    title: str,
    message: str,
    severity: str = "High",
    alert_id: str | None = None,
    db=None,
) -> List[Dict[str, Any]]:
    """Send configured Email + Slack + Teams notifications and persist delivery audit logs."""
    results = [
        send_email_notification(title, message, alert_id=alert_id),
        send_slack_notification(title, message, severity=severity),
        send_teams_notification(title, message, severity=severity),
    ]

    own_db = db is None
    session = db or SessionLocal()
    try:
        for res in results:
            session.add(
                NotificationLog(
                    alert_id=alert_id,
                    channel=res["channel"],
                    recipient=res["recipient"],
                    status=res["status"],
                    payload_summary=f"{title}: {message}"[:490],
                    error_message=res["detail"] if res["status"] != "SENT" else None,
                )
            )
        session.commit()
    finally:
        if own_db:
            session.close()
    return results
