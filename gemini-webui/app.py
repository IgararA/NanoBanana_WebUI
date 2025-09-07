from flask import Flask, render_template, request, jsonify, send_file, session
import os
import json
import uuid
import requests
from datetime import datetime
import time
import threading
from google import genai
from google.genai import types
from PIL import Image
from io import BytesIO
import base64
from werkzeug.utils import secure_filename
import logging

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('access.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# Configuration
UPLOAD_FOLDER = 'uploads'
GENERATED_FOLDER = 'generated'
HISTORY_FOLDER = 'history'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}

# Create directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(GENERATED_FOLDER, exist_ok=True)
os.makedirs(HISTORY_FOLDER, exist_ok=True)

# File cleanup function
def cleanup_old_files():
    """Clean up old files to prevent disk space issues"""
    import time
    
    current_time = time.time()
    max_age = 24 * 60 * 60  # 24 hours
    
    # Clean up upload folder
    for filename in os.listdir(UPLOAD_FOLDER):
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(filepath) and current_time - os.path.getmtime(filepath) > max_age:
            try:
                os.remove(filepath)
                print(f"Cleaned up old file: {filename}")
            except Exception as e:
                print(f"Error cleaning up file {filename}: {e}")
    
    # Clean up generated folder (keep recent files)
    for filename in os.listdir(GENERATED_FOLDER):
        filepath = os.path.join(GENERATED_FOLDER, filename)
        if os.path.exists(filepath) and current_time - os.path.getmtime(filepath) > max_age:
            try:
                os.remove(filepath)
                print(f"Cleaned up old generated file: {filename}")
            except Exception as e:
                print(f"Error cleaning up generated file {filename}: {e}")

# Run cleanup on startup
cleanup_old_files()

# Global variables
api_key = None
proxy_settings = {}
generation_history = []
current_generation = {}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_history_record(record):
    """Save generation record to history"""
    record_id = str(uuid.uuid4())
    record['id'] = record_id
    record['timestamp'] = datetime.now().isoformat()
    
    history_file = os.path.join(HISTORY_FOLDER, f"{record_id}.json")
    with open(history_file, 'w', encoding='utf-8') as f:
        json.dump(record, f, ensure_ascii=False, indent=2)
    
    return record_id

def load_history():
    """Load generation history"""
    history = []
    for filename in os.listdir(HISTORY_FOLDER):
        if filename.endswith('.json'):
            try:
                with open(os.path.join(HISTORY_FOLDER, filename), 'r', encoding='utf-8') as f:
                    record = json.load(f)
                    history.append(record)
            except Exception as e:
                print(f"Error loading history file {filename}: {e}")
    
    # Sort by timestamp (newest first)
    history.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
    return history

def get_genai_client():
    """Get configured GenAI client"""
    global api_key, proxy_settings
    
    if not api_key:
        raise ValueError("API key not set")
    
    # Configure proxy if needed
    client_config = {}
    if proxy_settings.get('enabled'):
        client_config['http_client'] = requests.Session()
        if proxy_settings.get('http'):
            client_config['http_client'].proxies = {
                'http': proxy_settings['http'],
                'https': proxy_settings.get('https', proxy_settings['http'])
            }
    
    return genai.Client(api_key=api_key, **client_config)

@app.route('/')
def index():
    # Get client IP address
    client_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.environ.get('REMOTE_ADDR', 'Unknown'))
    
    # Log the access with IP address
    logger.info(f"用户访问 - IP地址: {client_ip} - User-Agent: {request.headers.get('User-Agent', 'Unknown')}")
    
    return render_template('index.html')

@app.route('/api/set_api_key', methods=['POST'])
def set_api_key():
    global api_key
    data = request.json
    api_key = data.get('api_key')
    
    if not api_key:
        return jsonify({'success': False, 'message': 'API key is required'})
    
    return jsonify({'success': True})

@app.route('/api/verify_api', methods=['POST'])
def verify_api():
    try:
        client = get_genai_client()
        # Simple test to verify API key
        response = client.models.generate_content(
            model="gemini-2.5-flash-image-preview",
            contents=["Test"],
        )
        return jsonify({'success': True, 'message': 'API key is valid'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'API key verification failed: {str(e)}'})

@app.route('/api/set_proxy', methods=['POST'])
def set_proxy():
    global proxy_settings
    data = request.json
    proxy_settings = data
    return jsonify({'success': True})

@app.route('/api/generate_image', methods=['POST'])
def generate_image():
    global current_generation
    
    try:
        data = request.json
        prompt = data.get('prompt', '')
        
        if not prompt:
            return jsonify({'success': False, 'message': 'Prompt is required'})
        
        # Generate unique ID for this generation
        generation_id = str(uuid.uuid4())
        current_generation[generation_id] = {
            'status': 'processing',
            'progress': 0,
            'message': 'Initializing...',
            'start_time': time.time()
        }
        
        # Start generation in background thread
        def generate():
            try:
                client = get_genai_client()
                
                current_generation[generation_id].update({
                    'status': 'processing',
                    'progress': 20,
                    'message': 'Generating image...'
                })
                
                response = client.models.generate_content(
                    model="gemini-2.5-flash-image-preview",
                    contents=[prompt],
                )
                
                current_generation[generation_id].update({
                    'status': 'processing',
                    'progress': 80,
                    'message': 'Processing results...'
                })
                
                # Extract image from response
                generated_images = []
                for part in response.candidates[0].content.parts:
                    if part.inline_data is not None:
                        image = Image.open(BytesIO(part.inline_data.data))
                        
                        # Save image
                        image_filename = f"{generation_id}_{len(generated_images)}.png"
                        image_path = os.path.join(GENERATED_FOLDER, image_filename)
                        image.save(image_path)
                        
                        # Convert to base64 for web display
                        buffered = BytesIO()
                        image.save(buffered, format="PNG")
                        img_base64 = base64.b64encode(buffered.getvalue()).decode()
                        
                        generated_images.append({
                            'filename': image_filename,
                            'base64': f"data:image/png;base64,{img_base64}",
                            'path': image_path
                        })
                
                # Save to history
                history_record = {
                    'type': 'text2image',
                    'prompt': prompt,
                    'images': generated_images,
                    'generation_time': time.time() - current_generation[generation_id]['start_time']
                }
                save_history_record(history_record)
                
                current_generation[generation_id].update({
                    'status': 'completed',
                    'progress': 100,
                    'message': 'Generation completed',
                    'images': generated_images,
                    'history_record': history_record
                })
                
            except Exception as e:
                current_generation[generation_id].update({
                    'status': 'error',
                    'message': f'Generation failed: {str(e)}'
                })
        
        thread = threading.Thread(target=generate)
        thread.start()
        
        return jsonify({
            'success': True,
            'generation_id': generation_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error starting generation: {str(e)}'})

@app.route('/api/edit_image', methods=['POST'])
def edit_image():
    global current_generation
    
    try:
        if 'images' not in request.files:
            return jsonify({'success': False, 'message': 'No images uploaded'})
        
        files = request.files.getlist('images')
        prompt = request.form.get('prompt', '')
        
        if not prompt:
            return jsonify({'success': False, 'message': 'Prompt is required'})
        
        if not files or all(file.filename == '' for file in files):
            return jsonify({'success': False, 'message': 'No images selected'})
        
        # Generate unique ID for this generation
        generation_id = str(uuid.uuid4())
        current_generation[generation_id] = {
            'status': 'processing',
            'progress': 0,
            'message': 'Initializing...',
            'start_time': time.time()
        }
        
        # Read file data immediately to avoid "read of closed file" error
        file_data_list = []
        original_filenames = []
        
        for file in files:
            if file and allowed_file(file.filename):
                # Read file data into memory
                file_data = file.read()
                file_data_list.append(file_data)
                original_filenames.append(file.filename)
        
        # Start editing in background thread
        def edit():
            try:
                client = get_genai_client()
                
                # Process uploaded images from memory
                uploaded_images = []
                saved_filenames = []
                
                for i, file_data in enumerate(file_data_list):
                    try:
                        # Save file to disk
                        filename = secure_filename(original_filenames[i])
                        file_path = os.path.join(UPLOAD_FOLDER, f"{generation_id}_{filename}")
                        
                        with open(file_path, 'wb') as f:
                            f.write(file_data)
                        
                        # Open image with PIL
                        image = Image.open(BytesIO(file_data))
                        uploaded_images.append(image)
                        saved_filenames.append(filename)
                        
                    except Exception as e:
                        print(f"Error processing image {i}: {e}")
                        continue
                
                if not uploaded_images:
                    raise Exception("No valid images could be processed")
                
                current_generation[generation_id].update({
                    'status': 'processing',
                    'progress': 30,
                    'message': 'Processing uploaded images...'
                })
                
                # Prepare content for Gemini
                content = [prompt] + uploaded_images
                
                current_generation[generation_id].update({
                    'status': 'processing',
                    'progress': 60,
                    'message': 'Editing images...'
                })
                
                response = client.models.generate_content(
                    model="gemini-2.5-flash-image-preview",
                    contents=content,
                )
                
                current_generation[generation_id].update({
                    'status': 'processing',
                    'progress': 90,
                    'message': 'Processing results...'
                })
                
                # Extract edited images from response
                edited_images = []
                for part in response.candidates[0].content.parts:
                    if part.inline_data is not None:
                        try:
                            image = Image.open(BytesIO(part.inline_data.data))
                            
                            # Save image
                            image_filename = f"{generation_id}_edited_{len(edited_images)}.png"
                            image_path = os.path.join(GENERATED_FOLDER, image_filename)
                            image.save(image_path)
                            
                            # Convert to base64 for web display
                            buffered = BytesIO()
                            image.save(buffered, format="PNG")
                            img_base64 = base64.b64encode(buffered.getvalue()).decode()
                            
                            edited_images.append({
                                'filename': image_filename,
                                'base64': f"data:image/png;base64,{img_base64}",
                                'path': image_path
                            })
                        except Exception as e:
                            print(f"Error processing generated image: {e}")
                            continue
                
                if not edited_images:
                    raise Exception("No images were generated")
                
                # Save to history
                history_record = {
                    'type': 'image_edit',
                    'prompt': prompt,
                    'uploaded_images': saved_filenames,
                    'edited_images': edited_images,
                    'generation_time': time.time() - current_generation[generation_id]['start_time']
                }
                save_history_record(history_record)
                
                current_generation[generation_id].update({
                    'status': 'completed',
                    'progress': 100,
                    'message': 'Editing completed',
                    'images': edited_images,
                    'history_record': history_record
                })
                
            except Exception as e:
                print(f"Edit error: {e}")
                current_generation[generation_id].update({
                    'status': 'error',
                    'message': f'Editing failed: {str(e)}'
                })
        
        thread = threading.Thread(target=edit)
        thread.start()
        
        return jsonify({
            'success': True,
            'generation_id': generation_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error starting editing: {str(e)}'})

@app.route('/api/generation_status/<generation_id>')
def generation_status(generation_id):
    if generation_id in current_generation:
        return jsonify(current_generation[generation_id])
    else:
        return jsonify({'success': False, 'message': 'Generation not found'})

@app.route('/api/history')
def get_history():
    history = load_history()
    return jsonify({'success': True, 'history': history})

@app.route('/api/download/<filename>')
def download_image(filename):
    try:
        return send_file(os.path.join(GENERATED_FOLDER, filename), as_attachment=True)
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error downloading file: {str(e)}'})

@app.route('/api/clear_history', methods=['POST'])
def clear_history():
    try:
        for filename in os.listdir(HISTORY_FOLDER):
            if filename.endswith('.json'):
                os.remove(os.path.join(HISTORY_FOLDER, filename))
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error clearing history: {str(e)}'})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)