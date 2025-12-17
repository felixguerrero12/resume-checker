"""
Background tasks for resume processing.
"""

import os
import traceback
from celery_app import celery_app
from modules.database import Database
from modules.file_handler import FileHandler
from modules.resume_parser import ResumeParser
from modules.data_extractor import DataExtractor

# Initialize components
file_handler = FileHandler('uploads')
resume_parser = ResumeParser()
data_extractor = DataExtractor()

# Redis connection for progress tracking
import redis
redis_client = redis.Redis(
    host=os.environ.get('REDIS_HOST', 'localhost'),
    port=int(os.environ.get('REDIS_PORT', 6379)),
    db=1,  # Use different DB than Celery
    decode_responses=True
)


def update_progress(task_id, current, total, status, results=None):
    """Update progress in Redis."""
    import json
    progress_data = {
        'current': current,
        'total': total,
        'status': status,
        'percentage': int((current / total * 100)) if total > 0 else 0,
    }
    if results:
        progress_data['results'] = results
    
    redis_client.setex(
        f'progress:{task_id}',
        3600,  # Expire after 1 hour
        json.dumps(progress_data, default=str)  # default=str handles non-serializable types
    )


@celery_app.task(bind=True, name='process_resume_files')
def process_resume_files(self, file_data_list):
    """
    Process multiple resume files asynchronously.
    
    Args:
        file_data_list: List of dictionaries containing file info:
            - filename: Original filename
            - content: File content as base64 encoded string or bytes path
            - file_path: Path to saved file (optional)
    
    Returns:
        Dictionary with processing results
    """
    task_id = self.request.id
    total_files = len(file_data_list)
    results = {
        'processed': [],
        'duplicates': [],
        'errors': [],
        'total_files': total_files
    }
    
    # Initialize database connection
    db = Database()
    db.connect()
    
    try:
        update_progress(task_id, 0, total_files, 'started', results)
        
        for idx, file_data in enumerate(file_data_list):
            try:
                filename = file_data['filename']
                file_content = file_data.get('content')
                file_path = file_data.get('file_path')
                
                # If we have file_path, read from disk (more memory efficient)
                if file_path and os.path.exists(file_path):
                    with open(file_path, 'rb') as f:
                        file_content = f.read()
                
                if not file_content:
                    results['errors'].append({
                        'filename': filename,
                        'error': 'No file content available'
                    })
                    update_progress(task_id, idx + 1, total_files, 'processing', results)
                    continue
                
                # Compute hash
                from modules.file_handler import compute_file_hash
                file_hash = compute_file_hash(file_content)
                
                # Check for duplicates
                if db.check_hash_exists(file_hash):
                    results['duplicates'].append({
                        'filename': filename,
                        'hash': file_hash
                    })
                    # Clean up file if needed
                    if file_path and os.path.exists(file_path):
                        try:
                            os.remove(file_path)
                        except:
                            pass
                    update_progress(task_id, idx + 1, total_files, 'processing', results)
                    continue
                
                # Parse resume
                file_ext = os.path.splitext(filename)[1]
                resume_text = resume_parser.parse_from_bytes(file_content, file_ext)
                
                if not resume_text:
                    results['errors'].append({
                        'filename': filename,
                        'error': 'Failed to extract text from file'
                    })
                    if file_path and os.path.exists(file_path):
                        try:
                            os.remove(file_path)
                        except:
                            pass
                    update_progress(task_id, idx + 1, total_files, 'processing', results)
                    continue
                
                # Extract data
                extracted_data = data_extractor.extract_all(resume_text)
                
                # Move file to permanent storage (use hash as filename to avoid conflicts)
                permanent_storage_dir = 'uploads/resumes'
                os.makedirs(permanent_storage_dir, exist_ok=True)
                
                file_ext = os.path.splitext(filename)[1]
                permanent_file_path = os.path.join(permanent_storage_dir, f"{file_hash}{file_ext}")
                
                # Copy file to permanent location
                if file_path and os.path.exists(file_path):
                    import shutil
                    shutil.copy2(file_path, permanent_file_path)
                    # Keep original file in permanent storage, remove temp file
                    try:
                        os.remove(file_path)
                    except:
                        pass
                elif file_content:
                    # If we have content but no file_path, write directly
                    with open(permanent_file_path, 'wb') as f:
                        f.write(file_content)
                
                # Insert into database
                resume_id = db.insert_resume(
                    filename=filename,
                    file_hash=file_hash,
                    name=extracted_data.get('name'),
                    email=extracted_data.get('email'),
                    phone=extracted_data.get('phone'),
                    address=extracted_data.get('address'),
                    linkedin=extracted_data.get('linkedin'),
                    github=extracted_data.get('github'),
                    file_path=permanent_file_path  # Store file path
                )
                
                results['processed'].append({
                    'id': resume_id,
                    'filename': filename,
                    'name': extracted_data.get('name'),
                    'email': extracted_data.get('email'),
                    'phone': extracted_data.get('phone'),
                    'address': extracted_data.get('address'),
                    'linkedin': extracted_data.get('linkedin'),
                    'github': extracted_data.get('github'),
                    'hash': file_hash
                })
                
            except Exception as e:
                results['errors'].append({
                    'filename': file_data.get('filename', 'unknown'),
                    'error': f'Processing error: {str(e)}'
                })
                # Clean up file if exists
                file_path = file_data.get('file_path')
                if file_path and os.path.exists(file_path):
                    try:
                        os.remove(file_path)
                    except:
                        pass
            
            # Update progress
            update_progress(task_id, idx + 1, total_files, 'processing', results)
        
        # Final update
        update_progress(task_id, total_files, total_files, 'completed', results)
        
        return results
    
    except Exception as e:
        error_msg = f'Task error: {str(e)}\n{traceback.format_exc()}'
        update_progress(task_id, 0, total_files, 'failed', {'error': error_msg})
        raise
    
    finally:
        db.close()

