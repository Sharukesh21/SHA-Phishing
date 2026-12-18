import razorpay
import os
import hmac
import hashlib
from flask import current_app
from app.models.saas import Organization
from app.models.user import User
from app import db
import logging

logger = logging.getLogger(__name__)

class BillingService:
    @staticmethod
    def _get_client():
        key_id = os.getenv("RAZORPAY_KEY_ID", "rzp_test_placeholder")
        key_secret = os.getenv("RAZORPAY_KEY_SECRET", "secret_placeholder")
        return razorpay.Client(auth=(key_id, key_secret))

    @staticmethod
    def create_checkout_session(user_id, plan_id):
        client = BillingService._get_client()
        user = db.session.get(User, user_id)
        if not user:
            return None, "User not found"
            
        org = db.session.get(Organization, user.organization_id)
        if not org:
            return None, "Organization not found"

        # Create Razorpay customer if they don't have one
        if not org.razorpay_customer_id:
            try:
                customer = client.customer.create(data={
                    "name": org.name,
                    "email": org.billing_email,
                    "contact": "9999999999" # Placeholder, adjust if you have phone numbers
                })
                org.razorpay_customer_id = customer['id']
                db.session.commit()
            except Exception as e:
                logger.error(f"Error creating Razorpay customer: {e}")
                return None, "Failed to create customer"

        try:
            # Create a Subscription
            subscription = client.subscription.create(data={
                "plan_id": plan_id,
                "customer_id": org.razorpay_customer_id,
                "total_count": 120 # E.g., 10 years of monthly billing
            })
            
            return {
                "subscription_id": subscription['id'],
                "key_id": os.getenv("RAZORPAY_KEY_ID")
            }, None
        except Exception as e:
            logger.error(f"Error creating Razorpay subscription: {e}")
            return None, str(e)

    @staticmethod
    def handle_webhook(payload, sig_header):
        client = BillingService._get_client()
        webhook_secret = os.getenv('RAZORPAY_WEBHOOK_SECRET', 'secret_placeholder')
        
        try:
            # Verify signature manually
            expected_sig = hmac.new(
                bytes(webhook_secret, 'utf-8'),
                msg=payload,
                digestmod=hashlib.sha256
            ).hexdigest()
            
            if not hmac.compare_digest(expected_sig, sig_header):
                return False, "Invalid signature"
                
        except Exception as e:
            logger.error(f"Webhook signature error: {e}")
            return False, "Invalid signature format"

        import json
        try:
            event = json.loads(payload)
        except Exception:
            return False, "Invalid JSON"

        event_type = event.get('event')
        
        # Handle the subscription.charged event
        if event_type == 'subscription.charged':
            subscription_id = event['payload']['subscription']['entity']['id']
            customer_id = event['payload']['subscription']['entity']['customer_id']
            
            org = Organization.query.filter_by(razorpay_customer_id=customer_id).first()
            if org:
                org.razorpay_subscription_id = subscription_id
                # Logic to determine tier based on plan_id could go here
                # For now, default to pro
                org.tier = 'pro'
                db.session.commit()

        elif event_type in ['subscription.cancelled', 'subscription.halted']:
            subscription_id = event['payload']['subscription']['entity']['id']
            org = Organization.query.filter_by(razorpay_subscription_id=subscription_id).first()
            if org:
                org.tier = 'free'
                org.razorpay_subscription_id = None
                db.session.commit()

        return True, "Webhook processed"
