from flask import request, jsonify

def enforce_url_length():
    if request.is_json and 'url' in request.json:
        url = request.json.get('url', '')
        if url and len(url) > 2048:
            return jsonify({"error": "Payload too large. URL exceeds 2048 characters (ReDoS protection)."}), 413
