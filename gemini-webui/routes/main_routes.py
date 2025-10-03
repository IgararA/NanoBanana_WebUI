from flask import Blueprint, render_template, request
from utils import get_client_ip
from config import setup_logging

# Create main blueprint
main_bp = Blueprint('main', __name__)

# Setup logger
logger = setup_logging()

@main_bp.route('/')
def index():
    """Main page"""
    # Get client IP address
    client_ip = get_client_ip(request)

    # Log the access with IP address
    logger.info(f"用户访问 - IP地址: {client_ip} - User-Agent: {request.headers.get('User-Agent', 'Unknown')}")

    return render_template('index.html')