import uuid
import os
from werkzeug.utils import secure_filename
from config import ALLOWED_EXTENSIONS

def allowed_file(filename):
    """Check if file has allowed extension"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def generate_uuid():
    """Generate a unique UUID"""
    return str(uuid.uuid4())

def secure_filename_custom(filename):
    """Generate secure filename"""
    return secure_filename(filename)

def ensure_directories():
    """Create necessary directories if they don't exist"""
    from config import UPLOAD_FOLDER, GENERATED_FOLDER, HISTORY_FOLDER

    directories = [UPLOAD_FOLDER, GENERATED_FOLDER, HISTORY_FOLDER]
    for directory in directories:
        os.makedirs(directory, exist_ok=True)

def get_client_ip(request):
    """Get client IP address from request"""
    return request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR', 'Unknown'))