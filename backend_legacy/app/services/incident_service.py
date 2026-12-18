import logging
from datetime import datetime, timezone, timedelta
from app import db
from app.models.incident import Incident, IncidentNote
from app.models.scan import Scan
from app.models.saas import AuditLog

logger = logging.getLogger(__name__)

class IncidentService:
    @staticmethod
    def create_incident_from_scan(scan_id: int) -> Incident:
        """
        Creates an incident from a scan if one doesn't exist.
        Deduplicates based on organization and target within the last 24 hours.
        """
        scan = db.session.get(Scan, scan_id)
        if not scan or not scan.organization_id:
            return None
            
        # Only create incidents for suspicious/phishing
        if scan.status not in ('phishing', 'suspicious'):
            return None

        # Deduplication check: Is there an open incident for this target in this org recently?
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=24)
        existing_incident = Incident.query.filter(
            Incident.organization_id == scan.organization_id,
            Incident.title.like(f"%{scan.target}%"),
            Incident.status.in_(['NEW', 'ACKNOWLEDGED', 'INVESTIGATING', 'CONTAINMENT']),
            Incident.created_at >= cutoff_time
        ).first()

        if existing_incident:
            logger.info(f"Deduplicated scan {scan.id} to existing incident {existing_incident.id}")
            return existing_incident

        # Determine severity and priority
        severity = 'CRITICAL' if scan.risk_score > 90 else 'HIGH' if scan.status == 'phishing' else 'MEDIUM'
        priority = 'HIGH' if scan.status == 'phishing' else 'MEDIUM'

        incident = Incident(
            organization_id=scan.organization_id,
            scan_id=scan.id,
            title=f"Suspicious Detection: {scan.target[:100]}",
            description=f"Automated incident created from scan {scan.id}. Verdict: {scan.status} (Score: {scan.risk_score})",
            severity=severity,
            priority=priority,
            status='NEW'
        )
        
        db.session.add(incident)
        db.session.flush()

        # Audit Log
        audit = AuditLog(
            organization_id=scan.organization_id,
            user_id=None,
            action='incident.created',
            resource_type='incident',
            resource_id=str(incident.id),
            event_metadata={'scan_id': scan.id, 'severity': severity, 'target': scan.target}
        )
        db.session.add(audit)
        db.session.commit()
        
        try:
            from app.services.siem_service import SiemService
            SiemService.dispatch_event(scan.organization_id, "incident.created", {
                "incident_id": incident.id,
                "status": incident.status,
                "severity": incident.severity,
                "target": scan.target
            })
        except Exception as e:
            logger.error(f"Failed to dispatch incident creation webhook: {e}")
        
        logger.info(f"Created Incident {incident.id} for scan {scan.id}")
        return incident

    @staticmethod
    def update_incident(incident_id: int, user_id: int, org_id: int, data: dict) -> Incident:
        incident = db.session.get(Incident, incident_id)
        if not incident or incident.organization_id != org_id:
            return None

        allowed_fields = ['status', 'severity', 'priority', 'assignee_id']
        changes = {}
        
        # Validate status transitions
        valid_transitions = {
            'NEW': ['ACKNOWLEDGED', 'FALSE_POSITIVE'],
            'ACKNOWLEDGED': ['INVESTIGATING', 'FALSE_POSITIVE'],
            'INVESTIGATING': ['CONTAINMENT', 'RESOLVED', 'FALSE_POSITIVE'],
            'CONTAINMENT': ['RESOLVED'],
            'RESOLVED': ['INVESTIGATING'],  # Reopen
            'FALSE_POSITIVE': ['INVESTIGATING'] # Reopen
        }

        for field in allowed_fields:
            if field in data:
                new_val = data[field]
                old_val = getattr(incident, field)
                
                if field == 'status' and new_val != old_val:
                    if new_val not in valid_transitions.get(old_val, []):
                        raise ValueError(f"Invalid status transition from {old_val} to {new_val}")
                    
                    if new_val in ('RESOLVED', 'FALSE_POSITIVE'):
                        incident.resolved_at = datetime.now(timezone.utc)
                    elif old_val in ('RESOLVED', 'FALSE_POSITIVE'):
                        incident.resolved_at = None # Cleared on reopen
                        
                if new_val != old_val:
                    setattr(incident, field, new_val)
                    changes[field] = {'old': old_val, 'new': new_val}

        if changes:
            # Add audit log
            audit = AuditLog(
                organization_id=org_id,
                user_id=user_id,
                action='incident.updated',
                resource_type='incident',
                resource_id=str(incident.id),
                event_metadata={'changes': changes}
            )
            db.session.add(audit)
            db.session.commit()
            
            # SIEM webhook integration for state changes
            try:
                from app.services.siem_service import SiemService
                SiemService.dispatch_event(org_id, "incident.updated", {
                    "incident_id": incident.id,
                    "status": incident.status,
                    "severity": incident.severity,
                    "changes": changes
                })
            except Exception as e:
                logger.error(f"Failed to dispatch incident update webhook: {e}")

        return incident

    @staticmethod
    def add_note(incident_id: int, user_id: int, org_id: int, content: str) -> IncidentNote:
        incident = db.session.get(Incident, incident_id)
        if not incident or incident.organization_id != org_id:
            return None
            
        note = IncidentNote(
            incident_id=incident.id,
            author_id=user_id,
            content=content
        )
        db.session.add(note)
        
        audit = AuditLog(
            organization_id=org_id,
            user_id=user_id,
            action='incident.note_added',
            resource_type='incident',
            resource_id=str(incident.id),
            event_metadata={}
        )
        db.session.add(audit)
        
        db.session.commit()
        return note
