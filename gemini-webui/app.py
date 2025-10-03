from flask import Flask
import os
import logging

from config import SECRET_KEY, setup_logging
from utils import ensure_directories
from services.file_service import FileService
from routes.main_routes import main_bp
from routes.api_routes import api_bp

app = Flask(__name__)
app.secret_key = SECRET_KEY

# Setup logging
logger = setup_logging()

# Ensure necessary directories exist
ensure_directories()

# Run cleanup on startup
FileService.cleanup_old_files()

# Register blueprints
app.register_blueprint(main_bp)
app.register_blueprint(api_bp)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)