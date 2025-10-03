import json
import os
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from utils import generate_uuid
from config import HISTORY_FOLDER

class GenerationRecord:
    """Base class for generation records"""

    def __init__(self, record_type: str, prompt: str, images: List[Dict], generation_time: float):
        self.id = generate_uuid()
        self.type = record_type
        self.prompt = prompt
        self.images = images
        self.generation_time = generation_time
        self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        """Convert record to dictionary"""
        return {
            'id': self.id,
            'type': self.type,
            'prompt': self.prompt,
            'images': self.images,
            'generation_time': self.generation_time,
            'timestamp': self.timestamp
        }

class TextToImageRecord(GenerationRecord):
    """Text-to-image generation record"""

    def __init__(self, prompt: str, images: List[Dict], generation_time: float):
        super().__init__("text2image", prompt, images, generation_time)

class ImageEditRecord(GenerationRecord):
    """Image editing generation record"""

    def __init__(self, prompt: str, uploaded_images: List[str], edited_images: List[Dict], generation_time: float):
        super().__init__("image_edit", prompt, edited_images, generation_time)
        self.uploaded_images = uploaded_images

    def to_dict(self) -> Dict[str, Any]:
        """Convert record to dictionary"""
        base_dict = super().to_dict()
        base_dict['uploaded_images'] = self.uploaded_images
        return base_dict

class ConcurrentTextToImageRecord(GenerationRecord):
    """Concurrent text-to-image generation record"""

    def __init__(self, prompt: str, batch_images: List[Dict], num_generations: int, generation_time: float):
        super().__init__("concurrent_text2image", prompt, batch_images, generation_time)
        self.num_generations = num_generations

    def to_dict(self) -> Dict[str, Any]:
        """Convert record to dictionary"""
        base_dict = super().to_dict()
        base_dict['num_generations'] = self.num_generations
        return base_dict

class ConcurrentImageEditRecord(GenerationRecord):
    """Concurrent image editing generation record"""

    def __init__(self, prompt: str, uploaded_images: List[str], edited_batch_images: List[Dict], num_generations: int, generation_time: float):
        super().__init__("concurrent_image_edit", prompt, edited_batch_images, generation_time)
        self.uploaded_images = uploaded_images
        self.num_generations = num_generations

    def to_dict(self) -> Dict[str, Any]:
        """Convert record to dictionary"""
        base_dict = super().to_dict()
        base_dict['uploaded_images'] = self.uploaded_images
        base_dict['num_generations'] = self.num_generations
        return base_dict

class GenerationStatus:
    """Generation status tracking"""

    def __init__(self, generation_id: str):
        self.generation_id = generation_id
        self.status = 'processing'
        self.progress = 0
        self.message = 'Initializing...'
        self.start_time = time.time()
        self.images = []
        self.history_record = None
        self.batch_id = None
        self.generation_index = None

    def update(self, status: str = None, progress: int = None, message: str = None, images: List = None, history_record: Dict = None):
        """Update generation status"""
        if status is not None:
            self.status = status
        if progress is not None:
            self.progress = progress
        if message is not None:
            self.message = message
        if images is not None:
            self.images = images
        if history_record is not None:
            self.history_record = history_record

    def to_dict(self) -> Dict[str, Any]:
        """Convert status to dictionary"""
        return {
            'generation_id': self.generation_id,
            'status': self.status,
            'progress': self.progress,
            'message': self.message,
            'images': self.images,
            'history_record': self.history_record,
            'generation_time': time.time() - self.start_time if self.status == 'completed' else time.time() - self.start_time,
            'batch_id': self.batch_id,
            'generation_index': self.generation_index
        }

class ConcurrentGenerationStatus:
    """Status tracking for concurrent generations"""

    def __init__(self, batch_id: str, total_generations: int, prompt: str):
        self.batch_id = batch_id
        self.total_generations = total_generations
        self.completed_generations = 0
        self.failed_generations = 0
        self.generations = {}  # {generation_id: GenerationStatus}
        self.batch_status = 'processing'
        self.start_time = time.time()
        self.completed_images = []  # Images as they complete
        self.prompt = prompt
        self.type = 'concurrent_generation'

    def add_generation(self, generation_id: str, generation_status: GenerationStatus):
        """Add a generation to this batch"""
        generation_status.batch_id = self.batch_id
        self.generations[generation_id] = generation_status

    def update_progress(self):
        """Update overall progress based on individual generations"""
        self.completed_generations = sum(1 for g in self.generations.values() if g.status == 'completed')
        self.failed_generations = sum(1 for g in self.generations.values() if g.status == 'error')

        # Update completed images list
        self.completed_images = []
        for gen_status in self.generations.values():
            if gen_status.status == 'completed' and gen_status.images:
                for image in gen_status.images:
                    image['generation_id'] = gen_status.generation_id
                    image['generation_index'] = gen_status.generation_index
                    self.completed_images.append(image)

        # Update batch status
        if self.completed_generations + self.failed_generations == self.total_generations:
            if self.failed_generations == 0:
                self.batch_status = 'completed'
            elif self.completed_generations > 0:
                self.batch_status = 'partially_completed'
            else:
                self.batch_status = 'failed'

    def to_dict(self) -> Dict[str, Any]:
        """Convert batch status to dictionary"""
        self.update_progress()
        return {
            'batch_id': self.batch_id,
            'total_generations': self.total_generations,
            'completed_generations': self.completed_generations,
            'failed_generations': self.failed_generations,
            'batch_status': self.batch_status,
            'start_time': self.start_time,
            'prompt': self.prompt,
            'type': self.type,
            'completed_images': self.completed_images,
            'generations': {gid: g.to_dict() for gid, g in self.generations.items()},
            'progress': int((self.completed_generations / self.total_generations) * 100) if self.total_generations > 0 else 0,
            'generation_time': time.time() - self.start_time
        }

class HistoryManager:
    """Manage generation history"""

    @staticmethod
    def save_record(record: GenerationRecord) -> str:
        """Save generation record to history"""
        history_file = os.path.join(HISTORY_FOLDER, f"{record.id}.json")
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(record.to_dict(), f, ensure_ascii=False, indent=2)
        return record.id

    @staticmethod
    def load_history() -> List[Dict[str, Any]]:
        """Load generation history from files"""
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

    @staticmethod
    def clear_history() -> bool:
        """Clear all history files"""
        try:
            for filename in os.listdir(HISTORY_FOLDER):
                if filename.endswith('.json'):
                    os.remove(os.path.join(HISTORY_FOLDER, filename))
            return True
        except Exception as e:
            print(f"Error clearing history: {e}")
            return False