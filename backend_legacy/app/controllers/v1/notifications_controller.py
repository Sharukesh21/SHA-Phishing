from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.notification_service import NotificationService, NotificationRepository

notifications_bp = Blueprint('notifications_v1', __name__)
notification_service = NotificationService()
notification_repo = NotificationRepository()

_TYPE_TO_SEVERITY = {
    'threat_alert': 'critical',
    'threat': 'critical',
    'phishing': 'critical',
    'alert': 'warning',
    'warning': 'warning',
}


@notifications_bp.route('/', methods=['GET'])
@jwt_required()
def get_notifications():
    user_id = get_jwt_identity()
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    severity_filter = request.args.get('severity', '').lower().strip()

    try:
        limit = max(1, min(100, int(request.args.get('limit', 50))))
        offset = max(0, int(request.args.get('offset', 0)))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid limit or offset parameter"}), 400

    notifs = notification_repo.get_user_notifications(user_id, unread_only, limit)
    items = []
    for n in notifs:
        sev = getattr(n, 'severity', None) or _TYPE_TO_SEVERITY.get((n.type or '').lower(), 'info')
        if severity_filter and sev != severity_filter:
            continue
        items.append({
            "id": n.id,
            "type": n.type,
            "severity": sev,
            "title": n.title,
            "message": n.message,
            "link": n.link,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        })

    paginated = items[offset:offset + limit]
    return jsonify({"data": paginated, "meta": {"limit": limit, "offset": offset, "count": len(paginated)}})


@notifications_bp.route('/<int:notif_id>/read', methods=['POST'])
@jwt_required()
def mark_read(notif_id):
    user_id = get_jwt_identity()
    if notification_service.mark_as_read(notif_id, user_id):
        return jsonify({"message": "Marked as read"})
    return jsonify({"error": "Notification not found or unauthorized"}), 404
