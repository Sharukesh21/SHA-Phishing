from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.notification_service import NotificationService, NotificationRepository

notifications_bp = Blueprint('notifications_v1', __name__)
notification_service = NotificationService()
notification_repo = NotificationRepository()

@notifications_bp.route('/', methods=['GET'])
@jwt_required()
def get_notifications():
    user_id = get_jwt_identity()
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    limit = int(request.args.get('limit', 50))
    
    notifs = notification_repo.get_user_notifications(user_id, unread_only, limit)
    
    return jsonify({
        "data": [
            {
                "id": n.id,
                "type": n.type,
                "title": n.title,
                "message": n.message,
                "link": n.link,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat()
            } for n in notifs
        ]
    })

@notifications_bp.route('/<int:notif_id>/read', methods=['POST'])
@jwt_required()
def mark_read(notif_id):
    user_id = get_jwt_identity()
    if notification_service.mark_as_read(notif_id, user_id):
        return jsonify({"message": "Marked as read"})
    return jsonify({"error": "Notification not found or unauthorized"}), 404
