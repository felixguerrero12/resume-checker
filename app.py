"""
Resume Checker Application - Main Flask App
"""

from flask import Flask, request, render_template, redirect, url_for, jsonify, Response
import os
import csv
import json
import shutil
from io import StringIO
from modules.database import Database, init_database
from modules.file_handler import FileHandler, compute_file_hash
from modules.resume_parser import ResumeParser
from modules.data_extractor import DataExtractor

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size per file
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_FILES_PER_BATCH'] = 100  # Reasonable limit for synchronous processing

# Initialize components
file_handler = FileHandler(app.config['UPLOAD_FOLDER'])
resume_parser = ResumeParser()
data_extractor = DataExtractor()

# Initialize database on startup
init_database()


@app.route('/')
def index():
    """Home page with upload form."""
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload():
    """Handle file upload and process synchronously."""
    if 'files' not in request.files:
        return jsonify({'error': 'No files provided'}), 400
    
    files = request.files.getlist('files')
    if not files or all(f.filename == '' for f in files):
        return jsonify({'error': 'No files selected'}), 400
    
    total_files = len([f for f in files if f.filename])
    if total_files > app.config['MAX_FILES_PER_BATCH']:
        return jsonify({
            'error': f'Too many files ({total_files}). Maximum {app.config["MAX_FILES_PER_BATCH"]} files per batch.'
        }), 400
    
    # Initialize database connection
    db = Database()
    db.connect()
    
    results = {
        'processed': [],
        'duplicates': [],
        'errors': [],
        'total_files': 0
    }
    
    try:
        # Process each file synchronously
        for file in files:
            if not file.filename:
                continue
            
            try:
                # Validate file
                is_valid, error_msg = file_handler.validate_file(file)
                if not is_valid:
                    results['errors'].append({
                        'filename': file.filename,
                        'error': error_msg or 'Invalid file type'
                    })
                    continue
                
                # Read file content
                file_content = file.read()
                file.seek(0)  # Reset file pointer
                
                if not file_content:
                    results['errors'].append({
                        'filename': file.filename,
                        'error': 'File is empty'
                    })
                    continue
                
                # Compute hash
                file_hash = compute_file_hash(file_content)
                
                # Check for duplicates
                if db.check_hash_exists(file_hash):
                    results['duplicates'].append({
                        'filename': file.filename,
                        'hash': file_hash
                    })
                    continue
                
                # Parse resume to get raw text
                file_ext = os.path.splitext(file.filename)[1].lower()
                resume_text = resume_parser.parse_from_bytes(file_content, file_ext)
                
                if not resume_text:
                    results['errors'].append({
                        'filename': file.filename,
                        'error': 'Failed to extract text from file'
                    })
                    continue
                
                # Save raw text FIRST to uploads/raw/{hash}.txt
                # This ensures we have the exact raw text for analysis
                raw_text_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'raw')
                os.makedirs(raw_text_dir, exist_ok=True)
                raw_text_path = os.path.join(raw_text_dir, f"{file_hash}.txt")
                with open(raw_text_path, 'w', encoding='utf-8') as f:
                    f.write(resume_text)
                
                # Now use the raw text for all analysis
                # Re-read to ensure we're using exactly what was saved
                with open(raw_text_path, 'r', encoding='utf-8') as f:
                    raw_text_for_analysis = f.read()
                
                # Extract data using the raw text
                extracted_data = data_extractor.extract_all(raw_text_for_analysis)
                
                # Check for suspicious keywords using the raw text
                suspicious_keywords = data_extractor.check_suspicious_keywords(raw_text_for_analysis)
                suspicious_keywords_json = json.dumps(suspicious_keywords) if suspicious_keywords else None
                
                # Move file to permanent storage
                permanent_storage_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'resumes')
                os.makedirs(permanent_storage_dir, exist_ok=True)
                
                permanent_file_path = os.path.join(permanent_storage_dir, f"{file_hash}{file_ext}")
                
                # Save file to permanent location
                with open(permanent_file_path, 'wb') as f:
                    f.write(file_content)
                
                # Insert into database
                resume_id = db.insert_resume(
                    filename=file.filename,
                    file_hash=file_hash,
                    name=extracted_data.get('name'),
                    email=extracted_data.get('email'),
                    phone=extracted_data.get('phone'),
                    address=extracted_data.get('address'),
                    linkedin=extracted_data.get('linkedin'),
                    github=extracted_data.get('github'),
                    file_path=permanent_file_path,
                    suspicious_keywords=suspicious_keywords_json
                )
                
                results['processed'].append({
                    'id': resume_id,
                    'filename': file.filename,
                    'name': extracted_data.get('name'),
                    'email': extracted_data.get('email'),
                    'phone': extracted_data.get('phone'),
                    'address': extracted_data.get('address'),
                    'linkedin': extracted_data.get('linkedin'),
                    'github': extracted_data.get('github'),
                    'hash': file_hash,
                    'suspicious_keywords': suspicious_keywords
                })
                
            except Exception as e:
                results['errors'].append({
                    'filename': file.filename,
                    'error': f'Processing error: {str(e)}'
                })
        
        results['total_files'] = len(files)
        
        return jsonify({
            'status': 'completed',
            'results': results
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'error': str(e)
        }), 500
    
    finally:
        db.close()


@app.route('/resumes')
def list_resumes():
    """List all resumes with optional search and filter."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        search_term = request.args.get('search', '').strip()
        tag_filter = request.args.get('tag', '').strip()
        format_type = request.args.get('format', 'table')  # 'table' or 'json'
        
        if search_term:
            # Search resumes
            resumes = db_instance.search_resumes(search_term)
        elif tag_filter:
            # Filter by tag
            resumes = db_instance.filter_by_tag(tag_name=tag_filter)
        else:
            # Get all resumes
            resumes = db_instance.get_all_resumes()
        
        # Get tags and parse suspicious keywords for each resume
        for resume in resumes:
            resume['tags'] = db_instance.get_tags_for_resume(resume['id'])
            # Parse suspicious keywords from JSON string
            if resume.get('suspicious_keywords'):
                try:
                    resume['suspicious_keywords'] = json.loads(resume['suspicious_keywords'])
                except:
                    resume['suspicious_keywords'] = []
            else:
                resume['suspicious_keywords'] = []
        
        if format_type == 'json':
            return jsonify(resumes)
        
        # Get all tags for filter dropdown
        all_tags = db_instance.get_all_tags()
        
        return render_template('resumes.html', resumes=resumes, all_tags=all_tags, 
                             search_term=search_term, tag_filter=tag_filter)
    
    finally:
        db_instance.close()


@app.route('/api/resumes')
def api_resumes():
    """API endpoint for resumes (always returns JSON)."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        search_term = request.args.get('search', '').strip()
        tag_filter = request.args.get('tag', '').strip()
        tag_ids = request.args.getlist('tags')  # Multiple tags
        
        if tag_ids:
            # Filter by multiple tags
            tag_names = []
            all_tags = db_instance.get_all_tags()
            for tag_id in tag_ids:
                # Get tag name from ID (simplified - in production, use proper lookup)
                tag = next((t for t in all_tags if t['id'] == int(tag_id)), None)
                if tag:
                    tag_names.append(tag['tag_name'])
            if tag_names:
                resumes = db_instance.filter_by_multiple_tags(tag_names)
            else:
                resumes = []
        elif search_term:
            resumes = db_instance.search_resumes(search_term)
        elif tag_filter:
            resumes = db_instance.filter_by_tag(tag_name=tag_filter)
        else:
            resumes = db_instance.get_all_resumes()
        
        # Get tags and parse suspicious keywords for each resume
        for resume in resumes:
            resume['tags'] = db_instance.get_tags_for_resume(resume['id'])
            # Parse suspicious keywords from JSON string
            if resume.get('suspicious_keywords'):
                try:
                    resume['suspicious_keywords'] = json.loads(resume['suspicious_keywords'])
                except:
                    resume['suspicious_keywords'] = []
            else:
                resume['suspicious_keywords'] = []
        
        return jsonify(resumes)
    
    finally:
        db_instance.close()


@app.route('/tags', methods=['POST'])
def add_tags():
    """Add tags to selected resumes."""
    data = request.get_json()
    resume_ids = data.get('resume_ids', [])
    tag_names = data.get('tags', [])
    
    if not resume_ids or not tag_names:
        return jsonify({'error': 'resume_ids and tags are required'}), 400
    
    db_instance = Database()
    db_instance.connect()
    
    try:
        for tag_name in tag_names:
            db_instance.add_tag_by_name_to_multiple(resume_ids, tag_name.strip())
        
        return jsonify({'success': True, 'message': f'Tags added to {len(resume_ids)} resume(s)'})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    finally:
        db_instance.close()


@app.route('/tags/<int:resume_id>', methods=['DELETE'])
def remove_tag(resume_id):
    """Remove a tag from a resume."""
    data = request.get_json()
    tag_name = data.get('tag_name')
    
    if not tag_name:
        return jsonify({'error': 'tag_name is required'}), 400
    
    db_instance = Database()
    db_instance.connect()
    
    try:
        db_instance.remove_tag_by_name(resume_id, tag_name)
        return jsonify({'success': True, 'message': 'Tag removed'})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    finally:
        db_instance.close()


@app.route('/resumes/<int:resume_id>', methods=['DELETE'])
def delete_resume(resume_id):
    """Delete a resume and its associated file."""
    # Create a new database connection for this request (thread-safe)
    db_instance = Database()
    db_instance.connect()
    
    try:
        # Delete resume and get file path
        file_path = db_instance.delete_resume(resume_id)
        
        # Delete the associated file if it exists
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception as e:
                # Log error but don't fail the request if file deletion fails
                print(f"Error deleting file {file_path}: {str(e)}")
        
        return jsonify({'success': True, 'message': 'Resume deleted successfully'})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    finally:
        db_instance.close()


@app.route('/export/csv')
def export_csv():
    """Export resumes as CSV file."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        search_term = request.args.get('search', '').strip()
        tag_filter = request.args.get('tag', '').strip()
        
        if search_term:
            resumes = db_instance.search_resumes(search_term)
        elif tag_filter:
            resumes = db_instance.filter_by_tag(tag_name=tag_filter)
        else:
            resumes = db_instance.get_all_resumes()
        
        # Get tags and parse suspicious keywords for each resume
        for resume in resumes:
            resume['tags'] = db_instance.get_tags_for_resume(resume['id'])
            # Parse suspicious keywords from JSON string
            if resume.get('suspicious_keywords'):
                try:
                    resume['suspicious_keywords'] = json.loads(resume['suspicious_keywords'])
                except:
                    resume['suspicious_keywords'] = []
            else:
                resume['suspicious_keywords'] = []
        
        # Create CSV
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['ID', 'Filename', 'Name', 'Email', 'Phone', 'Address', 
                        'LinkedIn', 'GitHub', 'Tags', 'Upload Date', 'File Hash'])
        
        # Write data rows
        for resume in resumes:
            tags_str = ', '.join([tag['tag_name'] for tag in resume.get('tags', [])])
            writer.writerow([
                resume.get('id', ''),
                resume.get('filename', ''),
                resume.get('name', ''),
                resume.get('email', ''),
                resume.get('phone', ''),
                resume.get('address', ''),
                resume.get('linkedin', ''),
                resume.get('github', ''),
                tags_str,
                resume.get('upload_date', ''),
                resume.get('file_hash', '')
            ])
        
        # Create response
        output.seek(0)
        response = Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment; filename=resumes_export.csv'}
        )
        return response
    
    finally:
        db_instance.close()


@app.route('/export/json')
def export_json():
    """Export resumes as JSON file."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        search_term = request.args.get('search', '').strip()
        tag_filter = request.args.get('tag', '').strip()
        
        if search_term:
            resumes = db_instance.search_resumes(search_term)
        elif tag_filter:
            resumes = db_instance.filter_by_tag(tag_name=tag_filter)
        else:
            resumes = db_instance.get_all_resumes()
        
        # Get tags and parse suspicious keywords for each resume
        for resume in resumes:
            resume['tags'] = db_instance.get_tags_for_resume(resume['id'])
            # Parse suspicious keywords from JSON string
            if resume.get('suspicious_keywords'):
                try:
                    resume['suspicious_keywords'] = json.loads(resume['suspicious_keywords'])
                except:
                    resume['suspicious_keywords'] = []
            else:
                resume['suspicious_keywords'] = []
        
        # Convert to JSON (handle datetime serialization)
        def default_serializer(obj):
            if hasattr(obj, 'isoformat'):
                return obj.isoformat()
            raise TypeError(f'Object of type {type(obj)} is not JSON serializable')
        
        json_data = json.dumps(resumes, indent=2, default=default_serializer)
        
        # Create response
        response = Response(
            json_data,
            mimetype='application/json',
            headers={'Content-Disposition': 'attachment; filename=resumes_export.json'}
        )
        return response
    
    finally:
        db_instance.close()


@app.route('/resume/<int:resume_id>/download')
def download_resume(resume_id):
    """Download the original resume file."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        resume = db_instance.get_resume_by_id(resume_id)
        if not resume:
            return jsonify({'error': 'Resume not found'}), 404
        
        file_path = resume.get('file_path')
        if not file_path or not os.path.exists(file_path):
            return jsonify({'error': 'Resume file not found'}), 404
        
        from flask import send_file
        return send_file(
            file_path,
            as_attachment=True,
            download_name=resume.get('filename', f'resume_{resume_id}.pdf'),
            mimetype='application/pdf' if file_path.endswith('.pdf') else 'application/msword'
        )
    
    finally:
        db_instance.close()


@app.route('/resume/<int:resume_id>/view')
def view_resume(resume_id):
    """View the resume file in browser."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        resume = db_instance.get_resume_by_id(resume_id)
        if not resume:
            return jsonify({'error': 'Resume not found'}), 404
        
        file_path = resume.get('file_path')
        if not file_path or not os.path.exists(file_path):
            return jsonify({'error': 'Resume file not found'}), 404
        
        from flask import send_file
        return send_file(file_path)
    
    finally:
        db_instance.close()


@app.route('/resume/<int:resume_id>/raw')
def view_raw_text(resume_id):
    """View the raw text of the resume."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        resume = db_instance.get_resume_by_id(resume_id)
        if not resume:
            return jsonify({'error': 'Resume not found'}), 404
        
        file_hash = resume.get('file_hash')
        if not file_hash:
            return jsonify({'error': 'Resume hash not found'}), 404
        
        raw_text_path = os.path.join(app.config['UPLOAD_FOLDER'], 'raw', f"{file_hash}.txt")
        if not os.path.exists(raw_text_path):
            return jsonify({'error': 'Raw text file not found'}), 404
        
        with open(raw_text_path, 'r', encoding='utf-8') as f:
            raw_text = f.read()
        
        return Response(
            raw_text,
            mimetype='text/plain',
            headers={'Content-Disposition': f'inline; filename=resume_{resume_id}_raw.txt'}
        )
    
    finally:
        db_instance.close()


@app.route('/api/resume/<int:resume_id>/raw-text')
def get_raw_text_json(resume_id):
    """Get raw text as JSON for search purposes."""
    db_instance = Database()
    db_instance.connect()
    
    try:
        resume = db_instance.get_resume_by_id(resume_id)
        if not resume:
            return jsonify({'error': 'Resume not found'}), 404
        
        file_hash = resume.get('file_hash')
        if not file_hash:
            return jsonify({'error': 'Resume hash not found'}), 404
        
        raw_text_path = os.path.join(app.config['UPLOAD_FOLDER'], 'raw', f"{file_hash}.txt")
        if not os.path.exists(raw_text_path):
            return jsonify({'raw_text': ''})  # Return empty if file doesn't exist
        
        with open(raw_text_path, 'r', encoding='utf-8') as f:
            raw_text = f.read()
        
        return jsonify({
            'resume_id': resume_id,
            'raw_text': raw_text.lower()  # Return lowercase for case-insensitive search
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    
    finally:
        db_instance.close()


@app.route('/health')
def health():
    """Health check endpoint."""
    return jsonify({'status': 'ok', 'message': 'Application is running'})


if __name__ == '__main__':
    # Initialize database
    init_database()
    
    # Ensure upload directory exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Run Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
