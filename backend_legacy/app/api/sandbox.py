from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models.sandbox import SandboxJob
from app.models.user import User
from app.services.sandbox_guard import validate_sandbox_upload
from app.utils.tenant import apply_tenant_filter

sandbox_bp = Blueprint('sandbox_v1', __name__)


@sandbox_bp.route('/submit', methods=['POST'])
@jwt_required()
def submit_sandbox_job():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 401
    org_id = getattr(user, 'organization_id', None)

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    f = request.files['file']
    payload = f.read(10 * 1024 * 1024 + 1)
    ok, msg, sha256 = validate_sandbox_upload(f.filename or 'sample.bin', payload)
    if not ok:
        return jsonify({'error': msg}), 400

    # Deduplicate by sha256 + tenant
    existing = apply_tenant_filter(SandboxJob.query, SandboxJob, user_id, org_id).filter_by(sha256=sha256).first()
    if existing:
        return jsonify({'job_id': existing.id, 'status': existing.status, 'verdict': existing.verdict, 'sha256': existing.sha256}), 200

    # Static validation only — no dynamic sandbox engine attached, so verdict is 'inconclusive' (never fake 'safe')
    job = SandboxJob(
        user_id=user_id,
        organization_id=org_id,
        filename=(f.filename or 'sample.bin')[:256],
        sha256=sha256,
        status='COMPLETED',
        verdict='inconclusive',
    )
    db.session.add(job)
    db.session.commit()
    return jsonify({'job_id': job.id, 'status': job.status, 'verdict': job.verdict, 'sha256': job.sha256}), 202


@sandbox_bp.route('/jobs/<int:job_id>', methods=['GET'])
@jwt_required()
def get_sandbox_job(job_id):
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    org_id = getattr(user, 'organization_id', None) if user else None

    job = apply_tenant_filter(SandboxJob.query, SandboxJob, user_id, org_id).filter_by(id=job_id).first()
    if not job:
        return jsonify({'error': 'Sandbox job not found'}), 404
    return jsonify({
        'job_id': job.id,
        'filename': job.filename,
        'sha256': job.sha256,
        'status': job.status,
        'verdict': job.verdict,
    }), 200
