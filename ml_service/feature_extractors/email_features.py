import re
import email
from email import policy
from bs4 import BeautifulSoup

class EmailFeatureExtractor:
    @staticmethod
    def extract_features(raw_email_content):
        features = {}
        
        try:
            # Try to parse as full EML first
            msg = email.message_from_string(raw_email_content, policy=policy.default)
            subject = msg.get('subject', '')
            sender = msg.get('from', '')
            
            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body += part.get_payload(decode=True).decode(errors='ignore')
                    elif part.get_content_type() == "text/html":
                        html = part.get_payload(decode=True).decode(errors='ignore')
                        soup = BeautifulSoup(html, "html.parser")
                        body += soup.get_text()
            else:
                body = msg.get_payload(decode=True).decode(errors='ignore')
        except Exception:
            # Fallback for plain text passed directly
            body = raw_email_content
            subject = ""
            sender = ""

        content_lower = body.lower()
        
        # --- 1. Basic Stats ---
        features['body_length'] = len(body)
        features['subject_length'] = len(subject)
        
        # --- 2. Urgency and Manipulation ---
        urgency_words = ['urgent', 'immediate', 'action required', 'suspended', 'verify', 'update', 'password', 'alert', 'unauthorized']
        features['urgency_keyword_count'] = sum(1 for word in urgency_words if word in content_lower)
        
        # --- 3. Financial/Credential Requests ---
        financial_words = ['invoice', 'payment', 'transfer', 'bank', 'account', 'billing']
        features['financial_keyword_count'] = sum(1 for word in financial_words if word in content_lower)
        
        # --- 4. Links and HTML ---
        link_pattern = re.compile(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+')
        links = link_pattern.findall(body)
        features['link_count'] = len(links)
        
        # If any link is an IP address
        ip_pattern = re.compile(r'http[s]?://[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+')
        features['has_ip_link'] = 1 if any(ip_pattern.search(link) for link in links) else 0
        
        # --- 5. Sender Analysis ---
        # Check if the "From" name doesn't match the email domain (e.g., "PayPal Support <scammer@gmail.com>")
        features['suspicious_sender'] = 0
        if sender and '@' in sender:
            # Very basic check: If 'paypal' is in the display name but not in the domain
            display_name = sender.split('<')[0].lower()
            email_part = sender.split('<')[-1].lower()
            
            common_brands = ['paypal', 'apple', 'amazon', 'microsoft']
            for brand in common_brands:
                if brand in display_name and brand not in email_part:
                    features['suspicious_sender'] = 1
                    
        return features
