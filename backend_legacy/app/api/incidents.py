import logging
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.user import User
from app.models.incident import Incident, IncidentNote
from app.models.scan import Scan
from app.services.incident_service import IncidentService

logger = logging.getLogger(__name__)
incidents_bp = Blueprint('incidents', __name__)

def _get_user():
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    return user

@incidents_bp.route('', methods=['GET'])
@jwt_required()
def list_incidents():
    user = _get_user()
    if not user or not user.organization_id:
        return jsonify({"error": "Unauthorized"}), 403

    query = Incident.query.filter(Incident.organization_id == user.organization_id)

    status = request.args.get('status')
    if status:
        query = query.filter(Incident.status == status)
        
    severity = request.args.get('severity')
    if severity:
        query = query.filter(Incident.severity == severity)

    assignee_id = request.args.get('assignee_id')
    if assignee_id:
        if assignee_id.lower() == 'me':
            query = query.filter(Incident.assignee_id == user.id)
        elif assignee_id.lower() == 'unassigned':
            query = query.filter(Incident.assignee_id == None)
        else:
            query = query.filter(Incident.assignee_id == int(assignee_id))

    # Pagination
    page = int(request.args.get('page', 1))
    per_page = min(int(request.args.get('per_page', 50)), 100)
    
    pagination = query.order_by(Incident.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)

    data = []
    for inc in pagination.items:
        data.append({
            "id": inc.id,
            "title": inc.title,
            "status": inc.status,
            "severity": inc.severity,
            "priority": inc.priority,
            "assignee_id": inc.assignee_id,
            "created_at": inc.created_at.isoformat() + 'Z' if inc.created_at else None,
            "updated_at": inc.updated_at.isoformat() + 'Z' if inc.updated_at else None
        })

    return jsonify({
        "data": data,
        "meta": {
            "page": page,
            "per_page": per_page,
            "total_items": pagination.total,
            "total_pages": pagination.pages
        }
    }), 200

@incidents_bp.route('/<int:incident_id>', methods=['GET'])
@jwt_required()
def get_incident(incident_id):
    user = _get_user()
    if not user or not user.organization_id:
        return jsonify({"error": "Unauthorized"}), 403

    incident = db.session.get(Incident, incident_id)
    if not incident or incident.organization_id != user.organization_id:
        return jsonify({"error": "Incident not found"}), 404

    scan_data = None
    if incident.scan:
        scan_data = {
            "id": incident.scan.id,
            "target": incident.scan.target,
            "scan_type": incident.scan.scan_type,
            "risk_score": incident.scan.risk_score,
            "status": incident.scan.status,
            "details": incident.scan.details
        }

    notes_data = []
    for note in incident.notes.order_by(IncidentNote.created_at.asc()).all():
        notes_data.append({
            "id": note.id,
            "author_id": note.author_id,
            "content": note.content,
            "created_at": note.created_at.isoformat() + 'Z' if note.created_at else None
        })

    return jsonify({
        "id": incident.id,
        "title": incident.title,
        "description": incident.description,
        "status": incident.status,
        "severity": incident.severity,
        "priority": incident.priority,
        "assignee_id": incident.assignee_id,
        "created_at": incident.created_at.isoformat() + 'Z' if incident.created_at else None,
        "updated_at": incident.updated_at.isoformat() + 'Z' if incident.updated_at else None,
        "resolved_at": incident.resolved_at.isoformat() + 'Z' if incident.resolved_at else None,
        "resolution_reason": incident.resolution_reason,
        "scan": scan_data,
        "notes": notes_data
    }), 200

@incidents_bp.route('/<int:incident_id>', methods=['PATCH'])
@jwt_required()
def update_incident(incident_id):
    user = _get_user()
    if not user or not user.organization_id:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json(silent=True) or {}
    
    try:
        updated = IncidentService.update_incident(incident_id, user.id, user.organization_id, data)
        if not updated:
            return jsonify({"error": "Incident not found"}), 404
        return jsonify({"message": "Incident updated", "status": updated.status}), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        logger.error(f"Failed to update incident: {e}")
        return jsonify({"error": "Internal server error"}), 500

@incidents_bp.route('/<int:incident_id>/notes', methods=['POST'])
@jwt_required()
def add_incident_note(incident_id):
    user = _get_user()
    if not user or not user.organization_id:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json(silent=True) or {}
    content = data.get('content', '').strip()
    if not content:
        return jsonify({"error": "Note content is required"}), 400

    note = IncidentService.add_note(incident_id, user.id, user.organization_id, content)
    if not note:
        return jsonify({"error": "Incident not found"}), 404

    return jsonify({
        "message": "Note added",
        "note": {
            "id": note.id,
            "content": note.content,
            "created_at": note.created_at.isoformat() + 'Z' if note.created_at else None
        }
    }), 201
