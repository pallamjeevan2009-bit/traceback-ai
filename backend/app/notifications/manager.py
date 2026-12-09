import asyncio
import logging
import smtplib
from collections import defaultdict
from email.message import EmailMessage
from typing import Any, Optional

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Notification, User

logger = logging.getLogger(__name__)


class WebSocketManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = defaultdict(list)

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id].append(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket):
        conns = self.active_connections.get(user_id, [])
        if websocket in conns:
            conns.remove(websocket)
        if not conns and user_id in self.active_connections:
            del self.active_connections[user_id]

    async def send_to_user(self, user_id: str, payload: dict[str, Any]):
        conns = list(self.active_connections.get(user_id, []))
        dead = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(user_id, ws)

    def push_sync(self, user_id: str, payload: dict[str, Any]):
        """Safely schedule a WebSocket push from synchronous worker/service code."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.send_to_user(user_id, payload))
        except RuntimeError:
            pass


ws_manager = WebSocketManager()


def send_email_notification(to_email: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if not settings.SMTP_HOST:
        logger.info("[DEV EMAIL OUTBOX] To=%s | Subject=%s | Body=%s", to_email, subject, body)
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Email send failed (%s): %s", to_email, exc)
        return False


def dispatch_notification(
    db: Session,
    user_id: str,
    title: str,
    message: str,
    notification_type: str,
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[str] = None,
    dedup_key: Optional[str] = None,
    send_email: bool = True,
) -> Optional[Notification]:
    if dedup_key:
        existing = (
            db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.dedup_key == dedup_key)
            .first()
        )
        if existing:
            return existing

    user = db.query(User).filter(User.id == user_id).first()
    email_sent = False
    if send_email and user and user.email:
        email_sent = send_email_notification(
            user.email,
            f"[TraceBack AI] {title}",
            message,
        )

    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        dedup_key=dedup_key,
        email_sent=email_sent,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    ws_manager.push_sync(
        user_id,
        {
            "event": "notification",
            "data": {
                "id": notif.id,
                "title": notif.title,
                "message": notif.message,
                "notification_type": notif.notification_type,
                "related_entity_type": notif.related_entity_type,
                "related_entity_id": notif.related_entity_id,
                "is_read": notif.is_read,
                "created_at": notif.created_at.isoformat(),
            },
        },
    )
    return notif
