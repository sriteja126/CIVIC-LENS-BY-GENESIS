from typing import Optional
from sqlalchemy.orm import Session

from ..models import Notification


def create_notification(
    db: Session,
    user_id: Optional[str],
    title: str,
    message: str,
    notif_type: str = "info",
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
) -> None:
    if not user_id:
        return
    db.add(
        Notification(
            user_id=user_id,
            title=title,
            message=message,
            type=notif_type,
            entity_type=entity_type,
            entity_id=entity_id,
        )
    )
