import os
import time
import base64
from typing import List, Dict, Tuple
from PIL import Image
from io import BytesIO
from werkzeug.utils import secure_filename
from config import UPLOAD_FOLDER, GENERATED_FOLDER, MAX_FILE_AGE, ALLOWED_EXTENSIONS
from utils import allowed_file

class FileService:
    """Handle file operations"""

    @staticmethod
    def cleanup_old_files():
        """Clean up old files to prevent disk space issues"""
        current_time = time.time()

        # Clean up upload folder
        FileService._cleanup_directory(UPLOAD_FOLDER, current_time, "old file")

        # Clean up generated folder (keep recent files)
        FileService._cleanup_directory(GENERATED_FOLDER, current_time, "old generated file")

    @staticmethod
    def _cleanup_directory(directory: str, current_time: float, file_type: str):
        """Clean up files in a directory"""
        for filename in os.listdir(directory):
            filepath = os.path.join(directory, filename)
            if os.path.exists(filepath) and current_time - os.path.getmtime(filepath) > MAX_FILE_AGE:
                try:
                    os.remove(filepath)
                    print(f"Cleaned up {file_type}: {filename}")
                except Exception as e:
                    print(f"Error cleaning up {file_type} {filename}: {e}")

    @staticmethod
    def save_uploaded_file(file_data: bytes, filename: str, generation_id: str) -> Tuple[str, Image.Image]:
        """Save uploaded file and return path and PIL image"""
        try:
            secure_name = secure_filename(filename)
            file_path = os.path.join(UPLOAD_FOLDER, f"{generation_id}_{secure_name}")

            with open(file_path, 'wb') as f:
                f.write(file_data)

            # Open and validate the image
            image = Image.open(BytesIO(file_data))

            # Verify image is valid
            image.verify()

            # Reopen after verify
            image = Image.open(BytesIO(file_data))

            # Convert to RGB to ensure consistency
            if image.mode in ('RGBA', 'LA', 'P'):
                image = image.convert('RGB')

            return file_path, image

        except Exception as e:
            print(f"Error processing uploaded file {filename}: {e}")
            raise ValueError(f"Invalid image file: {filename}. Error: {str(e)}")

    @staticmethod
    def save_generated_image(image: Image.Image, generation_id: str, index: int) -> Dict[str, str]:
        """Save generated image and return metadata"""
        try:
            # Validate image input
            if not image or not hasattr(image, 'size'):
                raise ValueError("Invalid image object")

            # Create a fresh copy to avoid any stream issues
            try:
                image_copy = image.copy()
            except Exception as copy_error:
                print(f"Error copying image, creating new one: {copy_error}")
                # Create a fallback image if copying fails
                image_copy = Image.new('RGB', (512, 512), color='lightgray')
                from PIL import ImageDraw
                draw = ImageDraw.Draw(image_copy)
                draw.text((50, 50), "Copy Error", fill='black')

            # Ensure the image is in RGB mode to avoid processing issues
            if image_copy.mode in ('RGBA', 'LA', 'P'):
                image_copy = image_copy.convert('RGB')

            image_filename = f"{generation_id}_{index}.png"
            image_path = os.path.join(GENERATED_FOLDER, image_filename)

            # Ensure directory exists
            os.makedirs(GENERATED_FOLDER, exist_ok=True)

            # Save with optimization and error handling
            try:
                image_copy.save(image_path, format="PNG", optimize=True)
            except Exception as save_error:
                print(f"Error saving image to file, trying without optimization: {save_error}")
                image_copy.save(image_path, format="PNG")

            # Convert to base64 for web display with error handling
            try:
                buffered = BytesIO()
                image_copy.save(buffered, format="PNG", optimize=True)
                img_bytes = buffered.getvalue()

                # Ensure we have valid image data
                if len(img_bytes) == 0:
                    raise ValueError("Generated image bytes are empty")

                img_base64 = base64.b64encode(img_bytes).decode('utf-8')

                return {
                    'filename': image_filename,
                    'base64': f"data:image/png;base64,{img_base64}",
                    'path': image_path
                }
            except Exception as base64_error:
                print(f"Error creating base64, trying fallback: {base64_error}")
                # Try without optimization
                try:
                    buffered = BytesIO()
                    image_copy.save(buffered, format="PNG")
                    img_bytes = buffered.getvalue()
                    img_base64 = base64.b64encode(img_bytes).decode('utf-8')

                    return {
                        'filename': image_filename,
                        'base64': f"data:image/png;base64,{img_base64}",
                        'path': image_path
                    }
                except Exception as final_error:
                    raise ValueError(f"Failed to create base64 representation: {final_error}")

        except Exception as e:
            print(f"Error saving generated image: {e}")
            # Create a fallback image
            fallback_filename = f"{generation_id}_{index}_fallback.png"
            fallback_path = os.path.join(GENERATED_FOLDER, fallback_filename)

            # Ensure directory exists
            os.makedirs(GENERATED_FOLDER, exist_ok=True)

            # Create a simple error placeholder image
            try:
                fallback_img = Image.new('RGB', (512, 512), color='lightgray')
                from PIL import ImageDraw, ImageFont
                draw = ImageDraw.Draw(fallback_img)

                # Try to use a font, fall back to default if not available
                try:
                    font = ImageFont.truetype("arial.ttf", 20)
                except:
                    font = ImageFont.load_default()

                # Draw error message
                error_text = f"Error: {str(e)[:50]}..."
                draw.text((50, 50), error_text, fill='black', font=font)

                fallback_img.save(fallback_path, format="PNG")

                # Convert fallback to base64
                buffered = BytesIO()
                fallback_img.save(buffered, format="PNG")
                img_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')

                return {
                    'filename': fallback_filename,
                    'base64': f"data:image/png;base64,{img_base64}",
                    'path': fallback_path,
                    'error': True
                }
            except Exception as fallback_error:
                print(f"Error creating fallback image: {fallback_error}")
                # Raise the original error if fallback fails
                raise e

    @staticmethod
    def validate_uploaded_files(files) -> Tuple[List[bytes], List[str]]:
        """Validate and extract data from uploaded files"""
        file_data_list = []
        original_filenames = []

        for file in files:
            if file and allowed_file(file.filename):
                file_data = file.read()
                if len(file_data) <= 16 * 1024 * 1024:  # 16MB limit
                    file_data_list.append(file_data)
                    original_filenames.append(file.filename)
                else:
                    raise ValueError(f"File {file.filename} is too large")

        return file_data_list, original_filenames