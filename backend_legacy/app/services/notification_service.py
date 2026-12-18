from typing import Optional, List
from app.models.saas import Notification
from app.repositories.base_repository import BaseRepository
from app import socketio

class NotificationRepository(BaseRepository[Notification]):
    def __init__(self):
        super().__init__(Notification)

    def get_user_notifications(self, user_id: int, unread_only: bool = False, limit: int = 50) -> List[Notification]:
        query = self.model.query.filter_by(user_id=user_id)
        if unread_only:
            query = query.filter_by(is_read=False)
        return query.order_by(self.model.created_at.desc()).limit(limit).all()

class NotificationService:
    def __init__(self):
        self.repo = NotificationRepository()

    def send_notification(self, user_id: int, notif_type: str, title: str, message: str, link: Optional[str] = None) -> Notification:
        """Saves a notification to the database and broadcasts it via WebSocket."""
        notif = self.repo.create(
            user_id=user_id,
            type=notif_type,
            title=title,
            message=message,
            link=link
        )
        
        # Broadcast via WebSocket to the user's room
        socketio.emit('new_notification', {
            'id': notif.id,
            'type': notif.type,
            'title': notif.title,
            'message': notif.message,
            'link': notif.link,
            'created_at': notif.created_at.isoformat()
        }, room=f"user_{user_id}")
        
        return notif

    def mark_as_read(self, notif_id: int, user_id: int) -> bool:
        notif = self.repo.get_by_id(notif_id)
        if notif and notif.user_id == user_id:
            self.repo.update(notif, is_read=True)
            return True
        return False
