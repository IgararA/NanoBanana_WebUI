import requests
from typing import List, Dict, Any
from PIL import Image
from io import BytesIO
from google import genai
import concurrent.futures
import time
from config import API_KEY, PROXY_SETTINGS, DEFAULT_MODEL

class GenAIService:
    """Service for interacting with Google Gemini API"""

    @staticmethod
    def get_client():
        """Get configured GenAI client"""
        if not API_KEY:
            raise ValueError("API key not set")

        # Configure proxy if needed
        client_config = {}
        if PROXY_SETTINGS.get('enabled'):
            client_config['http_client'] = requests.Session()
            if PROXY_SETTINGS.get('http'):
                client_config['http_client'].proxies = {
                    'http': PROXY_SETTINGS['http'],
                    'https': PROXY_SETTINGS.get('https', PROXY_SETTINGS['http'])
                }

        return genai.Client(api_key=API_KEY, **client_config)

    @staticmethod
    def verify_api_key() -> bool:
        """Verify if the API key is valid"""
        try:
            client = GenAIService.get_client()
            response = client.models.generate_content(
                model=DEFAULT_MODEL,
                contents=["Test"],
            )
            return True
        except Exception as e:
            print(f"API key verification failed: {e}")
            return False

    @staticmethod
    def generate_text_to_image(prompt: str) -> List[Dict[str, str]]:
        """Generate images from text prompt"""
        client = GenAIService.get_client()
        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=[prompt],
        )

        return GenAIService._extract_images_from_response(response)

    @staticmethod
    def edit_images(prompt: str, images: List[Image.Image]) -> List[Dict[str, str]]:
        """Edit images based on prompt"""
        client = GenAIService.get_client()
        content = [prompt] + images

        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=content,
        )

        return GenAIService._extract_images_from_response(response)

    @staticmethod
    def _extract_images_from_response(response) -> List[Image.Image]:
        """Extract images from Gemini response"""
        generated_images = []

        try:
            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    # Validate image data
                    image_data = part.inline_data.data
                    if len(image_data) == 0:
                        print("Warning: Received empty image data")
                        continue

                    try:
                        # Open image and validate
                        image = Image.open(BytesIO(image_data))

                        # Verify image is valid by attempting to load it
                        image.verify()

                        # Reopen after verify (verify() closes the image)
                        image = Image.open(BytesIO(image_data))

                        # Convert to RGB to ensure consistency
                        if image.mode in ('RGBA', 'LA', 'P'):
                            image = image.convert('RGB')

                        generated_images.append(image)
                        print(f"Successfully extracted image: {image.size}, mode: {image.mode}")

                    except Exception as img_error:
                        print(f"Error processing image data: {img_error}")
                        continue

        except Exception as e:
            print(f"Error extracting images from response: {e}")

        return generated_images

    @staticmethod
    def set_api_key(api_key: str):
        """Set the API key"""
        global API_KEY
        API_KEY = api_key

    @staticmethod
    def set_proxy_settings(proxy_settings: Dict[str, Any]):
        """Set proxy settings"""
        global PROXY_SETTINGS
        PROXY_SETTINGS = proxy_settings

    @staticmethod
    def generate_concurrent_images(prompt: str, num_images: int) -> List[Dict[str, Any]]:
        """Generate multiple images concurrently"""
        print(f"Starting concurrent generation of {num_images} images")

        def generate_with_retry(prompt: str, max_retries: int = 2) -> List[Image.Image]:
            """Generate images with retry mechanism"""
            for attempt in range(max_retries + 1):
                try:
                    return GenAIService.generate_text_to_image(prompt)
                except Exception as e:
                    if attempt == max_retries:
                        raise e
                    print(f"Generation attempt {attempt + 1} failed, retrying... Error: {e}")
                    time.sleep(1)  # Wait before retry

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(num_images, 3)) as executor:
            # Submit all generation tasks
            future_to_index = {
                executor.submit(generate_with_retry, prompt): i
                for i in range(num_images)
            }

            results = []
            for future in concurrent.futures.as_completed(future_to_index):
                index = future_to_index[future]
                try:
                    generated_images = future.result(timeout=90)  # 90 second timeout per request

                    # Validate generated images
                    validated_images = []
                    for img in generated_images:
                        try:
                            # Convert to RGB if needed
                            if img.mode in ('RGBA', 'LA', 'P'):
                                img = img.convert('RGB')

                            # Test if image can be processed
                            test_buffer = BytesIO()
                            img.save(test_buffer, format="PNG")
                            test_buffer.seek(0)

                            # Create a copy to avoid threading issues
                            img_copy = img.copy()
                            img_copy.generation_index = index
                            validated_images.append(img_copy)

                        except Exception as img_error:
                            print(f"Warning: Generated image validation failed: {img_error}")
                            continue

                    results.extend(validated_images)
                    print(f"Generation {index} completed successfully with {len(validated_images)} images")
                except Exception as e:
                    print(f"Generation {index} failed: {e}")
                    # Create a fallback error image
                    try:
                        fallback_img = Image.new('RGB', (512, 512), color='lightgray')
                        from PIL import ImageDraw
                        draw = ImageDraw.Draw(fallback_img)
                        draw.text((50, 50), f"Generation Failed: {str(e)[:50]}...", fill='black')
                        fallback_img.generation_index = index
                        results.append(fallback_img)
                        print(f"Created fallback image for generation {index}")
                    except Exception as fallback_error:
                        print(f"Could not create fallback image: {fallback_error}")
                    continue

        print(f"Concurrent generation completed. Generated {len(results)} images total")
        return results

    @staticmethod
    def edit_concurrent_images(prompt: str, images: List[Image.Image], num_edits: int) -> List[Dict[str, Any]]:
        """Edit images concurrently"""
        print(f"Starting concurrent editing of {num_edits} versions")

        # Validate input images before processing
        valid_images = []
        for i, img in enumerate(images):
            try:
                # Verify image is valid
                if img.mode in ('RGBA', 'LA', 'P'):
                    img = img.convert('RGB')

                # Test if image can be saved
                test_buffer = BytesIO()
                img.save(test_buffer, format="PNG")
                test_buffer.seek(0)

                valid_images.append(img)
                print(f"Image {i} validated successfully")
            except Exception as e:
                print(f"Warning: Image {i} validation failed: {e}")
                continue

        if not valid_images:
            raise ValueError("No valid images to edit")

        def edit_with_retry(prompt: str, images: List[Image.Image], max_retries: int = 2) -> List[Image.Image]:
            """Edit images with retry mechanism"""
            for attempt in range(max_retries + 1):
                try:
                    return GenAIService.edit_images(prompt, images)
                except Exception as e:
                    if attempt == max_retries:
                        raise e
                    print(f"Edit attempt {attempt + 1} failed, retrying... Error: {e}")
                    time.sleep(1)  # Wait before retry

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(num_edits, 3)) as executor:
            # Submit all editing tasks with validated images
            future_to_index = {
                executor.submit(edit_with_retry, prompt, valid_images): i
                for i in range(num_edits)
            }

            results = []
            for future in concurrent.futures.as_completed(future_to_index):
                index = future_to_index[future]
                try:
                    edited_images = future.result(timeout=90)  # 90 second timeout per request
                    # Validate edited images
                    validated_edited_images = []
                    for img in edited_images:
                        try:
                            # Convert to RGB if needed
                            if img.mode in ('RGBA', 'LA', 'P'):
                                img = img.convert('RGB')
                            validated_edited_images.append(img)
                        except Exception as img_error:
                            print(f"Warning: Edited image validation failed: {img_error}")
                            continue

                    # Add generation index to each validated image
                    for img in validated_edited_images:
                        # Create a copy to avoid threading issues
                        img_copy = img.copy()
                        img_copy.generation_index = index
                        results.append(img_copy)

                    print(f"Edit generation {index} completed successfully with {len(validated_edited_images)} images")
                except Exception as e:
                    print(f"Edit generation {index} failed: {e}")
                    # Create a fallback error image
                    try:
                        fallback_img = Image.new('RGB', (512, 512), color='lightgray')
                        from PIL import ImageDraw
                        draw = ImageDraw.Draw(fallback_img)
                        draw.text((50, 50), f"Edit Failed: {str(e)[:50]}...", fill='black')
                        fallback_img.generation_index = index
                        results.append(fallback_img)
                        print(f"Created fallback image for generation {index}")
                    except Exception as fallback_error:
                        print(f"Could not create fallback image: {fallback_error}")
                    continue

        print(f"Concurrent editing completed. Generated {len(results)} edited images total")
        return results