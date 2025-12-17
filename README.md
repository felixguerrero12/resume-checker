# Resume Checker Application

A Python web application for uploading, parsing, and managing resume files. The application extracts structured data (name, email, phone, address, LinkedIn, GitHub) from PDF and DOC/DOCX files, stores them in a database, and provides a web interface for searching, filtering, and tagging resumes.

## Features

- **Multi-format Support**: Upload and parse PDF, DOC, and DOCX resume files
- **Data Extraction**: Automatically extracts:
  - Name
  - Email address
  - Phone number
  - Physical address
  - LinkedIn URL
  - GitHub URL
- **Duplicate Detection**: Uses SHA-256 hashing to detect and skip duplicate files
- **Synchronous Processing**: Files are processed immediately upon upload
- **Search & Filter**: Search resumes by any field or filter by tags
- **Tag Management**: Add tags to resumes for categorization and organization
- **Bulk Operations**: Select multiple resumes and apply tags in bulk
- **Export**: Export resume data as CSV or JSON
- **File Management**: Download or view original resume files

## Prerequisites

### For Manual Deployment

- Python 3.10 or higher
- pip (Python package manager)
- SQLite3 (included with Python)

### For Docker Deployment

- Docker Engine 20.10 or higher
- Docker Compose 2.0 or higher

## Manual Deployment

### Step 1: Clone or Navigate to Project Directory

```bash
cd resume-checker
```

### Step 2: Create Virtual Environment

```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Create Required Directories

```bash
mkdir -p uploads uploads/resumes database data
```

### Step 5: Set Environment Variables (Optional)

Create a `.env` file or set environment variables:

```bash
# Windows PowerShell
$env:FLASK_ENV="production"
$env:FLASK_APP="app.py"

# Linux/Mac
export FLASK_ENV=production
export FLASK_APP=app.py
```

### Step 6: Initialize Database

The database will be automatically created on first run. You can also manually initialize:

```bash
python -c "from modules.database import init_database; init_database()"
```

### Step 7: Start Flask Application

In another terminal window:

```bash
# Activate virtual environment first
python app.py
```

The application will be available at `http://localhost:5000`

## Docker Deployment

### Quick Start with Docker Compose

The easiest way to deploy is using Docker Compose, which sets up all services automatically:

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Stop and remove volumes (clears database and uploads)
docker-compose down -v
```

The application will be available at `http://localhost:5000`

### Docker Compose Services

The `docker-compose.yml` file includes one service:

1. **web**: Flask web application (handles all processing synchronously)

### Manual Docker Build

If you prefer to build and run containers manually:

```bash
# Build the image
docker build -t resume-checker .

# Run the web application
docker run -d \
  --name resume-checker \
  -p 5000:5000 \
  -v $(pwd)/database:/app/database \
  -v $(pwd)/uploads:/app/uploads \
  -e FLASK_ENV=production \
  -e FLASK_APP=app.py \
  resume-checker
```

**Note for Windows**: Replace `$(pwd)` with `%cd%` in PowerShell or use absolute paths.

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `FLASK_ENV` | `production` | Flask environment mode |
| `FLASK_APP` | `app.py` | Flask application entry point |

### Application Settings

Edit `app.py` to modify:

- `MAX_CONTENT_LENGTH`: Maximum file size per file (default: 16MB)
- `MAX_FILES_PER_BATCH`: Maximum files per upload batch (default: 100, for synchronous processing)
- `UPLOAD_FOLDER`: Directory for uploaded files (default: `uploads`)

**Note**: Since files are processed synchronously, it's recommended to keep `MAX_FILES_PER_BATCH` at 100 or lower to avoid timeouts. For larger batches, consider uploading in multiple smaller batches.

## Usage

### Web Interface

1. **Upload Resumes**: Navigate to `http://localhost:5000` and upload one or more resume files
2. **View Resumes**: Click "View All Resumes" to see all processed resumes
3. **Search**: Use the search box to find resumes by any field (name, email, filename, etc.)
4. **Filter by Tags**: Select a tag from the dropdown to filter resumes
5. **Add Tags**: Select one or more resumes and add tags (comma-separated)
6. **Export**: Export resume data as CSV or JSON
7. **Download**: Click on a resume to download the original file

### API Endpoints

#### Upload Files
```
POST /upload
Content-Type: multipart/form-data
Body: files[] (multiple files)

Response: {
  "status": "completed",
  "results": {
    "processed": [...],
    "duplicates": [...],
    "errors": [...],
    "total_files": 5
  }
}
```

Note: Files are processed synchronously. The response is returned after all files have been processed.

#### List Resumes
```
GET /resumes?search=<term>&tag=<tag_name>&format=table|json

Response: Array of resume objects
```

#### API Resumes (JSON only)
```
GET /api/resumes?search=<term>&tag=<tag_name>&tags[]=<id1>&tags[]=<id2>

Response: JSON array of resume objects
```

#### Add Tags
```
POST /tags
Content-Type: application/json
Body: {
  "resume_ids": [1, 2, 3],
  "tags": ["engineer", "python"]
}

Response: {
  "success": true,
  "message": "Tags added to 3 resume(s)"
}
```

#### Remove Tag
```
DELETE /tags/<resume_id>
Content-Type: application/json
Body: {
  "tag_name": "engineer"
}

Response: {
  "success": true,
  "message": "Tag removed"
}
```

#### Delete Resume
```
DELETE /resumes/<resume_id>

Response: {
  "success": true,
  "message": "Resume deleted successfully"
}
```

#### Export CSV
```
GET /export/csv?search=<term>&tag=<tag_name>

Response: CSV file download
```

#### Export JSON
```
GET /export/json?search=<term>&tag=<tag_name>

Response: JSON file download
```

#### Download Resume File
```
GET /resume/<resume_id>/download

Response: Original resume file download
```

#### View Resume File
```
GET /resume/<resume_id>/view

Response: Resume file displayed in browser
```

#### Health Check
```
GET /health

Response: {
  "status": "ok",
  "message": "Application is running"
}
```

## Project Structure

```
resume-checker/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── Dockerfile             # Docker image definition
├── docker-compose.yml     # Docker Compose configuration
├── modules/
│   ├── __init__.py
│   ├── database.py        # Database operations
│   ├── file_handler.py    # File upload and validation
│   ├── resume_parser.py   # Text extraction from files
│   └── data_extractor.py  # Data extraction from text
├── templates/
│   ├── base.html          # Base template
│   ├── index.html         # Upload page
│   ├── results.html       # Upload results page
│   └── resumes.html       # Resume list page
├── database/
│   └── resumes.db         # SQLite database (created automatically)
└── uploads/
    └── resumes/           # Stored resume files
```

## Troubleshooting

### Database Errors

**Error**: `sqlite3.OperationalError: database is locked`

**Solutions**:
- Ensure only one process is accessing the database at a time
- Check for stale database connections
- Restart the application

### File Upload Errors

**Error**: `413 Request Entity Too Large`

**Solutions**:
- Increase `MAX_CONTENT_LENGTH` in `app.py`
- Reduce file size or split into smaller batches
- Check web server (nginx/apache) upload limits if using reverse proxy

### Port Already in Use

**Error**: `Address already in use`

**Solutions**:
- Change port in `app.py`: `app.run(host='0.0.0.0', port=5001)`
- Or change port mapping in `docker-compose.yml`: `"5001:5000"`

## Development

### Running in Development Mode

```bash
# Set Flask to development mode
export FLASK_ENV=development  # Linux/Mac
$env:FLASK_ENV="development"  # Windows PowerShell

# Run with debug mode
python app.py
```

### Testing

```bash
# Run tests (if available)
python -m pytest

# Or run specific test file
python -m pytest tests/test_database.py
```

## License

This project is provided as-is for educational and personal use.

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review application logs: `docker-compose logs -f`
3. Check Celery worker logs: `docker-compose logs celery-worker`
4. Verify all services are running: `docker-compose ps`
