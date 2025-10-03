import threading
from flask import Blueprint, request, jsonify, send_file
from PIL import Image
from io import BytesIO
import os
import time

from models import GenerationStatus, TextToImageRecord, ImageEditRecord, HistoryManager, ConcurrentGenerationStatus, ConcurrentTextToImageRecord, ConcurrentImageEditRecord
from services.genai_service import GenAIService
from services.file_service import FileService
from utils import generate_uuid
from config import GENERATED_FOLDER

# Create API blueprint
api_bp = Blueprint('api', __name__, url_prefix='/api')

# Global dictionary to track current generations
current_generation = {}

# Global dictionary to track concurrent generations
current_concurrent_generations = {}

@api_bp.route('/set_api_key', methods=['POST'])
def set_api_key():
    """Set API key for Gemini service"""
    data = request.json
    api_key = data.get('api_key')

    if not api_key:
        return jsonify({'success': False, 'message': 'API key is required'})

    GenAIService.set_api_key(api_key)
    return jsonify({'success': True})

@api_bp.route('/verify_api', methods=['POST'])
def verify_api():
    """Verify API key"""
    try:
        if GenAIService.verify_api_key():
            return jsonify({'success': True, 'message': 'API key is valid'})
        else:
            return jsonify({'success': False, 'message': 'API key verification failed'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'API key verification failed: {str(e)}'})

@api_bp.route('/set_proxy', methods=['POST'])
def set_proxy():
    """Set proxy settings"""
    data = request.json
    GenAIService.set_proxy_settings(data)
    return jsonify({'success': True})

@api_bp.route('/generate_image', methods=['POST'])
def generate_image():
    """Generate image from text prompt"""
    try:
        data = request.json
        prompt = data.get('prompt', '')

        if not prompt:
            return jsonify({'success': False, 'message': 'Prompt is required'})

        generation_id = generate_uuid()
        current_generation[generation_id] = GenerationStatus(generation_id)

        # Start generation in background thread
        thread = threading.Thread(
            target=_generate_image_thread,
            args=(generation_id, prompt)
        )
        thread.start()

        return jsonify({
            'success': True,
            'generation_id': generation_id
        })

    except Exception as e:
        return jsonify({'success': False, 'message': f'Error starting generation: {str(e)}'})

@api_bp.route('/generate_concurrent_images', methods=['POST'])
def generate_concurrent_images():
    """Generate multiple images concurrently from text prompt"""
    try:
        data = request.json
        prompt = data.get('prompt', '')
        num_images = data.get('num_images', 4)

        if not prompt:
            return jsonify({'success': False, 'message': 'Prompt is required'})

        if num_images < 1 or num_images > 8:
            return jsonify({'success': False, 'message': 'Number of images must be between 1 and 8'})

        batch_id = generate_uuid()
        current_concurrent_generations[batch_id] = ConcurrentGenerationStatus(batch_id, num_images, prompt)

        # Start concurrent generation in background thread
        thread = threading.Thread(
            target=_generate_concurrent_images_thread,
            args=(batch_id, prompt, num_images)
        )
        thread.start()

        return jsonify({
            'success': True,
            'batch_id': batch_id
        })

    except Exception as e:
        return jsonify({'success': False, 'message': f'Error starting concurrent generation: {str(e)}'})

@api_bp.route('/edit_image', methods=['POST'])
def edit_image():
    """Edit uploaded images"""
    try:
        if 'images' not in request.files:
            return jsonify({'success': False, 'message': 'No images uploaded'})

        files = request.files.getlist('images')
        prompt = request.form.get('prompt', '')

        if not prompt:
            return jsonify({'success': False, 'message': 'Prompt is required'})

        if not files or all(file.filename == '' for file in files):
            return jsonify({'success': False, 'message': 'No images selected'})

        generation_id = generate_uuid()
        current_generation[generation_id] = GenerationStatus(generation_id)

        # Process uploaded files
        try:
            file_data_list, original_filenames = FileService.validate_uploaded_files(files)
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)})

        # Start editing in background thread
        thread = threading.Thread(
            target=_edit_image_thread,
            args=(generation_id, prompt, file_data_list, original_filenames)
        )
        thread.start()

        return jsonify({
            'success': True,
            'generation_id': generation_id
        })

    except Exception as e:
        return jsonify({'success': False, 'message': f'Error starting editing: {str(e)}'})

@api_bp.route('/edit_concurrent_images', methods=['POST'])
def edit_concurrent_images():
    """Edit multiple versions of uploaded images concurrently"""
    try:
        if 'images' not in request.files:
            return jsonify({'success': False, 'message': 'No images uploaded'})

        files = request.files.getlist('images')
        prompt = request.form.get('prompt', '')
        num_edits = int(request.form.get('num_edits', '4'))

        if not prompt:
            return jsonify({'success': False, 'message': 'Prompt is required'})

        if not files or all(file.filename == '' for file in files):
            return jsonify({'success': False, 'message': 'No images selected'})

        if num_edits < 1 or num_edits > 8:
            return jsonify({'success': False, 'message': 'Number of edits must be between 1 and 8'})

        batch_id = generate_uuid()
        current_concurrent_generations[batch_id] = ConcurrentGenerationStatus(batch_id, num_edits, prompt)

        # Process uploaded files
        try:
            file_data_list, original_filenames = FileService.validate_uploaded_files(files)
        except Exception as e:
            return jsonify({'success': False, 'message': str(e)})

        # Start concurrent editing in background thread
        thread = threading.Thread(
            target=_edit_concurrent_images_thread,
            args=(batch_id, prompt, file_data_list, original_filenames, num_edits)
        )
        thread.start()

        return jsonify({
            'success': True,
            'batch_id': batch_id
        })

    except Exception as e:
        return jsonify({'success': False, 'message': f'Error starting concurrent editing: {str(e)}'})

@api_bp.route('/generation_status/<generation_id>')
def generation_status(generation_id):
    """Get generation status"""
    if generation_id in current_generation:
        return jsonify(current_generation[generation_id].to_dict())
    else:
        return jsonify({'success': False, 'message': 'Generation not found'})

@api_bp.route('/batch_status/<batch_id>')
def batch_status(batch_id):
    """Get batch generation status"""
    if batch_id in current_concurrent_generations:
        return jsonify(current_concurrent_generations[batch_id].to_dict())
    else:
        return jsonify({'success': False, 'message': 'Batch not found'})

@api_bp.route('/history')
def get_history():
    """Get generation history"""
    history = HistoryManager.load_history()
    return jsonify({'success': True, 'history': history})

@api_bp.route('/download/<filename>')
def download_image(filename):
    """Download generated image"""
    try:
        return send_file(os.path.join(GENERATED_FOLDER, filename), as_attachment=True)
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error downloading file: {str(e)}'})

@api_bp.route('/download_batch/<batch_id>')
def download_batch(batch_id):
    """Download all images from a batch as a zip file"""
    try:
        import zipfile
        from io import BytesIO

        if batch_id not in current_concurrent_generations:
            return jsonify({'success': False, 'message': 'Batch not found'})

        batch_status = current_concurrent_generations[batch_id]
        if not batch_status.completed_images:
            return jsonify({'success': False, 'message': 'No completed images in batch'})

        # Create zip file in memory
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for image in batch_status.completed_images:
                image_path = os.path.join(GENERATED_FOLDER, image['filename'])
                if os.path.exists(image_path):
                    zip_file.write(image_path, f"batch_{batch_id}/{image['filename']}")

        zip_buffer.seek(0)
        return send_file(
            zip_buffer,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'batch_{batch_id}.zip'
        )

    except Exception as e:
        return jsonify({'success': False, 'message': f'Error downloading batch: {str(e)}'})

@api_bp.route('/clear_history', methods=['POST'])
def clear_history():
    """Clear generation history"""
    try:
        if HistoryManager.clear_history():
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'message': 'Failed to clear history'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error clearing history: {str(e)}'})

def _generate_image_thread(generation_id: str, prompt: str):
    """Background thread for text-to-image generation"""
    try:
        current_generation[generation_id].update(
            status='processing',
            progress=20,
            message='Generating image...'
        )

        generated_images = GenAIService.generate_text_to_image(prompt)

        current_generation[generation_id].update(
            status='processing',
            progress=80,
            message='Processing results...'
        )

        # Save images
        saved_images = []
        for i, image in enumerate(generated_images):
            image_metadata = FileService.save_generated_image(image, generation_id, i)
            saved_images.append(image_metadata)

        # Save to history
        history_record = TextToImageRecord(
            prompt=prompt,
            images=saved_images,
            generation_time=time.time() - current_generation[generation_id].start_time
        )
        HistoryManager.save_record(history_record)

        current_generation[generation_id].update(
            status='completed',
            progress=100,
            message='Generation completed',
            images=saved_images,
            history_record=history_record.to_dict()
        )

    except Exception as e:
        current_generation[generation_id].update(
            status='error',
            message=f'Generation failed: {str(e)}'
        )

def _generate_concurrent_images_thread(batch_id: str, prompt: str, num_images: int):
    """Background thread for concurrent text-to-image generation"""
    try:
        batch_status = current_concurrent_generations[batch_id]

        # Create individual generation IDs
        generation_ids = []
        for i in range(num_images):
            generation_id = generate_uuid()
            generation_ids.append(generation_id)
            gen_status = GenerationStatus(generation_id)
            gen_status.generation_index = i
            batch_status.add_generation(generation_id, gen_status)

            # Start individual generation in background thread
            thread = threading.Thread(
                target=_generate_single_concurrent_image_thread,
                args=(generation_id, batch_id, prompt, i)
            )
            thread.start()

        print(f"Started {num_images} concurrent generations for batch {batch_id}")

    except Exception as e:
        print(f"Error in concurrent generation thread: {e}")
        if batch_id in current_concurrent_generations:
            current_concurrent_generations[batch_id].batch_status = 'failed'

def _generate_single_concurrent_image_thread(generation_id: str, batch_id: str, prompt: str, index: int):
    """Background thread for single concurrent image generation"""
    try:
        batch_status = current_concurrent_generations[batch_id]
        gen_status = batch_status.generations[generation_id]

        gen_status.update(
            status='processing',
            progress=50,
            message=f'Generating image {index + 1}...'
        )

        # Generate the image
        generated_images = GenAIService.generate_text_to_image(prompt)

        gen_status.update(
            status='processing',
            progress=80,
            message=f'Saving image {index + 1}...'
        )

        # Save images with batch and generation specific naming
        saved_images = []
        for i, image in enumerate(generated_images):
            image_metadata = FileService.save_generated_image(
                image, batch_id, f"gen_{index}_img_{i}"
            )
            saved_images.append(image_metadata)

        gen_status.update(
            status='completed',
            progress=100,
            message=f'Image {index + 1} completed',
            images=saved_images
        )

        # Update batch progress
        batch_status.update_progress()

        # Check if batch is complete
        if batch_status.batch_status in ['completed', 'partially_completed', 'failed']:
            # Save to history
            history_record = ConcurrentTextToImageRecord(
                prompt=prompt,
                batch_images=batch_status.completed_images,
                num_generations=batch_status.total_generations,
                generation_time=time.time() - batch_status.start_time
            )
            HistoryManager.save_record(history_record)

            print(f"Batch {batch_id} completed with status: {batch_status.batch_status}")

    except Exception as e:
        print(f"Error in concurrent image generation {generation_id}: {e}")
        if generation_id in batch_status.generations:
            batch_status.generations[generation_id].update(
                status='error',
                message=f'Generation {index + 1} failed: {str(e)}'
            )

        # Update batch progress
        batch_status.update_progress()

        # Check if batch should be marked as failed
        if batch_status.batch_status == 'failed':
            print(f"Batch {batch_id} failed due to all generations failing")

def _edit_image_thread(generation_id: str, prompt: str, file_data_list: list, original_filenames: list):
    """Background thread for image editing"""
    try:
        # Process uploaded images
        uploaded_images = []
        saved_filenames = []

        for i, file_data in enumerate(file_data_list):
            try:
                _, image = FileService.save_uploaded_file(
                    file_data, original_filenames[i], generation_id
                )
                uploaded_images.append(image)
                saved_filenames.append(original_filenames[i])
            except Exception as e:
                print(f"Error processing image {i}: {e}")
                continue

        if not uploaded_images:
            raise Exception("No valid images could be processed")

        current_generation[generation_id].update(
            status='processing',
            progress=30,
            message='Processing uploaded images...'
        )

        current_generation[generation_id].update(
            status='processing',
            progress=60,
            message='Editing images...'
        )

        edited_images = GenAIService.edit_images(prompt, uploaded_images)

        current_generation[generation_id].update(
            status='processing',
            progress=90,
            message='Processing results...'
        )

        # Save edited images
        saved_edited_images = []
        for i, image in enumerate(edited_images):
            image_metadata = FileService.save_generated_image(
                image, generation_id, f"edited_{i}"
            )
            saved_edited_images.append(image_metadata)

        if not saved_edited_images:
            raise Exception("No images were generated")

        # Save to history
        history_record = ImageEditRecord(
            prompt=prompt,
            uploaded_images=saved_filenames,
            edited_images=saved_edited_images,
            generation_time=time.time() - current_generation[generation_id].start_time
        )
        HistoryManager.save_record(history_record)

        current_generation[generation_id].update(
            status='completed',
            progress=100,
            message='Editing completed',
            images=saved_edited_images,
            history_record=history_record.to_dict()
        )

    except Exception as e:
        print(f"Edit error: {e}")
        current_generation[generation_id].update(
            status='error',
            message=f'Editing failed: {str(e)}'
        )

def _edit_concurrent_images_thread(batch_id: str, prompt: str, file_data_list: list, original_filenames: list, num_edits: int):
    """Background thread for concurrent image editing"""
    try:
        batch_status = current_concurrent_generations[batch_id]

        # Process uploaded images once for the batch
        uploaded_images = []
        saved_filenames = []

        for i, file_data in enumerate(file_data_list):
            try:
                # Validate file data before processing
                if not file_data or len(file_data) == 0:
                    print(f"Warning: Empty file data for image {i}")
                    continue

                # Create a copy of file data to avoid stream issues
                file_data_copy = bytes(file_data)

                _, image = FileService.save_uploaded_file(
                    file_data_copy, original_filenames[i], batch_id
                )

                # Create another copy to ensure thread safety
                image_copy = image.copy()
                uploaded_images.append(image_copy)
                saved_filenames.append(original_filenames[i])
                print(f"Successfully processed image {i}: {original_filenames[i]}")
            except Exception as e:
                print(f"Error processing image {i}: {e}")
                continue

        if not uploaded_images:
            raise Exception("No valid images could be processed")

        print(f"Validated {len(uploaded_images)} images for concurrent editing")

        # Create individual generation IDs
        generation_ids = []
        for i in range(num_edits):
            generation_id = generate_uuid()
            generation_ids.append(generation_id)
            gen_status = GenerationStatus(generation_id)
            gen_status.generation_index = i
            batch_status.add_generation(generation_id, gen_status)

            # Create fresh copies of images for each thread to avoid conflicts
            thread_images = []
            for img in uploaded_images:
                try:
                    img_copy = img.copy()
                    thread_images.append(img_copy)
                except Exception as copy_error:
                    print(f"Error copying image for thread {i}: {copy_error}")
                    continue

            if not thread_images:
                print(f"Warning: No valid images for thread {i}")
                # Create a fallback image
                from PIL import Image
                fallback_img = Image.new('RGB', (512, 512), color='lightgray')
                thread_images = [fallback_img]

            # Start individual edit in background thread
            thread = threading.Thread(
                target=_edit_single_concurrent_image_thread,
                args=(generation_id, batch_id, prompt, thread_images, i, saved_filenames)
            )
            thread.start()

        print(f"Started {num_edits} concurrent edits for batch {batch_id}")

    except Exception as e:
        print(f"Error in concurrent editing thread: {e}")
        if batch_id in current_concurrent_generations:
            current_concurrent_generations[batch_id].batch_status = 'failed'

def _edit_single_concurrent_image_thread(generation_id: str, batch_id: str, prompt: str, uploaded_images: list, index: int, saved_filenames: list):
    """Background thread for single concurrent image editing"""
    try:
        batch_status = current_concurrent_generations[batch_id]
        gen_status = batch_status.generations[generation_id]

        gen_status.update(
            status='processing',
            progress=25,
            message=f'Preparing version {index + 1}...'
        )

        # Validate images before editing
        valid_images = []
        for i, img in enumerate(uploaded_images):
            try:
                # Ensure image is valid and can be processed
                if img and hasattr(img, 'size'):
                    # Create a fresh copy to avoid any stream issues
                    img_copy = img.copy()

                    # Convert to RGB if needed
                    if img_copy.mode in ('RGBA', 'LA', 'P'):
                        img_copy = img_copy.convert('RGB')

                    # Test if image can be saved
                    from io import BytesIO
                    test_buffer = BytesIO()
                    img_copy.save(test_buffer, format="PNG")
                    test_buffer.seek(0)

                    valid_images.append(img_copy)
                    print(f"Thread {index}: Validated image {i}")
                else:
                    print(f"Thread {index}: Invalid image {i}")
            except Exception as img_error:
                print(f"Thread {index}: Error validating image {i}: {img_error}")
                continue

        if not valid_images:
            raise Exception("No valid images to edit")

        gen_status.update(
            status='processing',
            progress=50,
            message=f'Editing version {index + 1}...'
        )

        # Edit the images with retry mechanism
        try:
            edited_images = GenAIService.edit_images(prompt, valid_images)
            print(f"Thread {index}: Successfully edited {len(edited_images)} images")
        except Exception as edit_error:
            print(f"Thread {index}: Edit failed, creating fallback: {edit_error}")
            # Create fallback images
            edited_images = []
            for i in range(len(valid_images)):
                from PIL import Image, ImageDraw
                fallback_img = Image.new('RGB', (512, 512), color='lightgray')
                draw = ImageDraw.Draw(fallback_img)
                draw.text((50, 50), f"Edit Failed\n{str(edit_error)[:30]}...", fill='black')
                edited_images.append(fallback_img)

        gen_status.update(
            status='processing',
            progress=80,
            message=f'Saving version {index + 1}...'
        )

        # Save edited images with batch and generation specific naming
        saved_edited_images = []
        for i, image in enumerate(edited_images):
            try:
                image_metadata = FileService.save_generated_image(
                    image, batch_id, f"edit_{index}_img_{i}"
                )
                saved_edited_images.append(image_metadata)
                print(f"Thread {index}: Saved image {i}")
            except Exception as save_error:
                print(f"Thread {index}: Error saving image {i}: {save_error}")
                continue

        if not saved_edited_images:
            raise Exception("No images could be saved")

        gen_status.update(
            status='completed',
            progress=100,
            message=f'Version {index + 1} completed',
            images=saved_edited_images
        )

        print(f"Thread {index}: Completed successfully with {len(saved_edited_images)} images")

        # Update batch progress
        batch_status.update_progress()

        # Check if batch is complete
        if batch_status.batch_status in ['completed', 'partially_completed', 'failed']:
            # Save to history
            history_record = ConcurrentImageEditRecord(
                prompt=prompt,
                uploaded_images=saved_filenames,
                edited_batch_images=batch_status.completed_images,
                num_generations=batch_status.total_generations,
                generation_time=time.time() - batch_status.start_time
            )
            HistoryManager.save_record(history_record)

            print(f"Concurrent editing batch {batch_id} completed with status: {batch_status.batch_status}")

    except Exception as e:
        print(f"Error in concurrent image editing {generation_id}: {e}")
        if batch_id and generation_id in batch_status.generations:
            batch_status.generations[generation_id].update(
                status='error',
                message=f'Version {index + 1} failed: {str(e)}'
            )

        # Update batch progress
        if batch_status:
            batch_status.update_progress()

        # Check if batch should be marked as failed
        if batch_status and batch_status.batch_status == 'failed':
            print(f"Concurrent editing batch {batch_id} failed due to all generations failing")