import os
from dotenv import load_dotenv
from app import create_app

# Load environment variables
load_dotenv()

# Determine configuration to use
config_name = os.environ.get('FLASK_ENV', 'development').strip()
app = create_app(config_name)

if __name__ == '__main__':
    from app import socketio
    port = int(os.environ.get('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, debug=app.config.get('DEBUG', False), allow_unsafe_werkzeug=True)
