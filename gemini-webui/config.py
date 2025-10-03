import os
import logging
from logging import basicConfig, getLogger

# Flask Configuration
SECRET_KEY = os.urandom(24)

# Directory Configuration
UPLOAD_FOLDER = 'uploads'
GENERATED_FOLDER = 'generated'
HISTORY_FOLDER = 'history'

# File Configuration
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16MB

# Cleanup Configuration
MAX_FILE_AGE = 24 * 60 * 60  # 24 hours

# Logging Configuration
def setup_logging():
    basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler('access.log', encoding='utf-8')
        ]
    )
    return getLogger(__name__)

# Gemini API Configuration
DEFAULT_MODEL = "gemini-2.5-flash-image-preview"

# Global Variables
API_KEY = None
PROXY_SETTINGS = {}