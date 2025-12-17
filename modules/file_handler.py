"""
File Handler Module for resume checker application.
Handles file upload, validation, and hash computation.
"""

import os
import hashlib
from werkzeug.utils import secure_filename
from werkzeug.datastructures import FileStorage
from typing import List, Dict, Tuple, Optional


# Allowed file extensions
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}


def allowed_file(filename: str) -> bool:
    """
    Check if file has an allowed extension.
    
    Args:
        filename: Name of the file
        
    Returns:
        True if file extension is allowed, False otherwise
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def compute_file_hash(file_content: bytes) -> str:
    """
    Compute SHA-256 hash of file content.
    
    Args:
        file_content: File content as bytes
        
    Returns:
        SHA-256 hash as hexadecimal string
    """
    sha256_hash = hashlib.sha256()
    sha256_hash.update(file_content)
    return sha256_hash.hexdigest()


class FileHandler:
    """Handles file uploads, validation, and hash computation."""
    
    def __init__(self, upload_folder: str = "uploads"):
        """
        Initialize FileHandler.
        
        Args:
            upload_folder: Directory to store uploaded files temporarily
        """
        self.upload_folder = upload_folder
        os.makedirs(upload_folder, exist_ok=True)
    
    def validate_file(self, file: FileStorage) -> Tuple[bool, Optional[str]]:
        """
        Validate uploaded file.
        
        Args:
            file: Flask file storage object
            
        Returns:
            Tuple of (is_valid, error_message)
            is_valid: True if file is valid, False otherwise
            error_message: Error message if invalid, None if valid
        """
        if not file or file.filename == '':
            return False, "No file selected"
        
        if not allowed_file(file.filename):
            return False, f"File type not allowed. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"
        
        return True, None
    
    def process_uploaded_file(self, file: FileStorage) -> Dict[str, any]:
        """
        Process uploaded file: validate, compute hash, and save temporarily.
        
        Args:
            file: Flask file storage object
            
        Returns:
            Dictionary with keys:
                - filename: Original filename
                - secure_filename: Secure filename for storage
                - file_hash: SHA-256 hash of file content
                - file_path: Path to saved file (if saved)
                - content: File content as bytes
                - error: Error message if processing failed
        """
        result = {
            'filename': file.filename,
            'secure_filename': None,
            'file_hash': None,
            'file_path': None,
            'content': None,
            'error': None
        }
        
        # Validate file
        is_valid, error_msg = self.validate_file(file)
        if not is_valid:
            result['error'] = error_msg
            return result
        
        # Get secure filename
        secure_name = secure_filename(file.filename)
        result['secure_filename'] = secure_name
        
        # Read file content
        file_content = file.read()
        file.seek(0)  # Reset file pointer for potential future use
        
        # Compute hash immediately (before any processing)
        file_hash = compute_file_hash(file_content)
        result['file_hash'] = file_hash
        result['content'] = file_content
        
        # Save file temporarily (will be used if not duplicate)
        file_path = os.path.join(self.upload_folder, secure_name)
        try:
            with open(file_path, 'wb') as f:
                f.write(file_content)
            result['file_path'] = file_path
        except Exception as e:
            result['error'] = f"Error saving file: {str(e)}"
            return result
        
        return result
    
    def process_multiple_files(self, files: List[FileStorage]) -> List[Dict[str, any]]:
        """
        Process multiple uploaded files.
        
        Args:
            files: List of Flask file storage objects
            
        Returns:
            List of processing results (same format as process_uploaded_file)
        """
        results = []
        for file in files:
            if file and file.filename:  # Only process non-empty files
                result = self.process_uploaded_file(file)
                results.append(result)
        return results
    
    def cleanup_file(self, file_path: str):
        """
        Delete a temporary file.
        
        Args:
            file_path: Path to file to delete
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Error deleting file {file_path}: {str(e)}")
    
    def cleanup_files(self, file_paths: List[str]):
        """
        Delete multiple temporary files.
        
        Args:
            file_paths: List of file paths to delete
        """
        for file_path in file_paths:
            self.cleanup_file(file_path)

