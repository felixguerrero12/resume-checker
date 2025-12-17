"""
Database module for resume checker application.
Handles database initialization and schema creation.
"""

import sqlite3
import os
from datetime import datetime
from typing import Optional


class Database:
    """Database manager for resume checker application."""
    
    def __init__(self, db_path: str = "database/resumes.db"):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.conn: Optional[sqlite3.Connection] = None
        
    def connect(self):
        """Create database connection."""
        # Ensure database directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row  # Enable column access by name
        return self.conn
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None
    
    def initialize(self):
        """
        Initialize database schema.
        Creates all necessary tables if they don't exist.
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        
        # Create resumes table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS resumes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                upload_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                name TEXT,
                email TEXT,
                phone TEXT,
                address TEXT,
                linkedin TEXT,
                github TEXT,
                file_hash TEXT NOT NULL UNIQUE,
                file_path TEXT,
                suspicious_keywords TEXT
            )
        """)
        
        # Create tags table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tag_name TEXT NOT NULL UNIQUE
            )
        """)
        
        # Create resume_tags junction table (many-to-many relationship)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS resume_tags (
                resume_id INTEGER NOT NULL,
                tag_id INTEGER NOT NULL,
                PRIMARY KEY (resume_id, tag_id),
                FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE,
                FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
            )
        """)
        
        # Create index on file_hash for faster duplicate checks
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_file_hash ON resumes(file_hash)
        """)
        
        # Create index on resume_id in junction table for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_resume_tags_resume_id ON resume_tags(resume_id)
        """)
        
        # Create index on tag_id in junction table for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_resume_tags_tag_id ON resume_tags(tag_id)
        """)
        
        # Add file_path column if it doesn't exist (migration for existing databases)
        try:
            cursor.execute("ALTER TABLE resumes ADD COLUMN file_path TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists
        
        # Add suspicious_keywords column if it doesn't exist (migration for existing databases)
        try:
            cursor.execute("ALTER TABLE resumes ADD COLUMN suspicious_keywords TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists
        try:
            cursor.execute("ALTER TABLE resumes ADD COLUMN file_path TEXT")
        except sqlite3.OperationalError:
            # Column already exists, ignore
            pass
        
        self.conn.commit()
        print("Database initialized successfully")
    
    def check_hash_exists(self, file_hash: str) -> bool:
        """
        Check if a file hash already exists in the database.
        
        Args:
            file_hash: SHA-256 hash of the file
            
        Returns:
            True if hash exists, False otherwise
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("SELECT id FROM resumes WHERE file_hash = ?", (file_hash,))
        result = cursor.fetchone()
        return result is not None
    
    def get_resume_by_hash(self, file_hash: str) -> Optional[dict]:
        """
        Get resume record by file hash.
        
        Args:
            file_hash: SHA-256 hash of the file
            
        Returns:
            Resume record as dictionary or None if not found
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM resumes WHERE file_hash = ?", (file_hash,))
        row = cursor.fetchone()
        
        if row:
            return dict(row)
        return None
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()
    
    def insert_resume(self, filename: str, file_hash: str, name: str = None, 
                     email: str = None, phone: str = None, address: str = None,
                     linkedin: str = None, github: str = None, file_path: str = None,
                     suspicious_keywords: str = None) -> int:
        """
        Insert a new resume record.
        
        Args:
            filename: Original filename
            file_hash: SHA-256 hash of the file
            name: Extracted name
            email: Extracted email
            phone: Extracted phone number
            address: Extracted address
            linkedin: LinkedIn URL
            github: GitHub URL
            file_path: Path to stored resume file
            suspicious_keywords: JSON string of suspicious keywords found
            
        Returns:
            ID of the inserted record
            
        Raises:
            sqlite3.IntegrityError: If hash already exists (duplicate)
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO resumes (filename, file_hash, name, email, phone, address, linkedin, github, file_path, suspicious_keywords)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (filename, file_hash, name, email, phone, address, linkedin, github, file_path, suspicious_keywords))
        
        self.conn.commit()
        return cursor.lastrowid
    
    def get_resume_by_id(self, resume_id: int) -> Optional[dict]:
        """
        Get resume by ID.
        
        Args:
            resume_id: Resume ID
            
        Returns:
            Resume record as dictionary or None if not found
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM resumes WHERE id = ?", (resume_id,))
        row = cursor.fetchone()
        
        if row:
            return dict(row)
        return None
    
    def get_all_resumes(self) -> list:
        """
        Get all resumes.
        
        Returns:
            List of resume records as dictionaries
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM resumes ORDER BY upload_date DESC")
        rows = cursor.fetchall()
        
        return [dict(row) for row in rows]
    
    def search_resumes(self, search_term: str) -> list:
        """
        Search resumes by filename, hash, name, email, phone, address, linkedin, or github.
        Uses LIKE pattern matching for flexible search.
        
        Args:
            search_term: Search term to match against any field
            
        Returns:
            List of matching resume records as dictionaries
        """
        if not self.conn:
            self.connect()
        
        search_pattern = f'%{search_term}%'
        cursor = self.conn.cursor()
        
        cursor.execute("""
            SELECT * FROM resumes
            WHERE filename LIKE ? 
               OR file_hash LIKE ?
               OR name LIKE ?
               OR email LIKE ?
               OR phone LIKE ?
               OR address LIKE ?
               OR linkedin LIKE ?
               OR github LIKE ?
            ORDER BY upload_date DESC
        """, (search_pattern, search_pattern, search_pattern, search_pattern,
              search_pattern, search_pattern, search_pattern, search_pattern))
        
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    
    def filter_by_tag(self, tag_id: int = None, tag_name: str = None) -> list:
        """
        Filter resumes by tag.
        Can filter by tag_id or tag_name.
        
        Args:
            tag_id: Tag ID to filter by (optional)
            tag_name: Tag name to filter by (optional)
            
        Returns:
            List of resume records that have the specified tag
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        
        if tag_id:
            cursor.execute("""
                SELECT r.* FROM resumes r
                INNER JOIN resume_tags rt ON r.id = rt.resume_id
                WHERE rt.tag_id = ?
                ORDER BY r.upload_date DESC
            """, (tag_id,))
        elif tag_name:
            cursor.execute("""
                SELECT r.* FROM resumes r
                INNER JOIN resume_tags rt ON r.id = rt.resume_id
                INNER JOIN tags t ON rt.tag_id = t.id
                WHERE t.tag_name = ?
                ORDER BY r.upload_date DESC
            """, (tag_name,))
        else:
            return []
        
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    
    def filter_by_multiple_tags(self, tag_names: list) -> list:
        """
        Filter resumes that have ALL of the specified tags.
        
        Args:
            tag_names: List of tag names
            
        Returns:
            List of resume records that have all specified tags
        """
        if not tag_names:
            return []
        
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        
        # Create placeholders for SQL IN clause
        placeholders = ','.join(['?'] * len(tag_names))
        
        cursor.execute(f"""
            SELECT r.* FROM resumes r
            WHERE r.id IN (
                SELECT rt.resume_id FROM resume_tags rt
                INNER JOIN tags t ON rt.tag_id = t.id
                WHERE t.tag_name IN ({placeholders})
                GROUP BY rt.resume_id
                HAVING COUNT(DISTINCT t.tag_name) = ?
            )
            ORDER BY r.upload_date DESC
        """, tuple(tag_names) + (len(tag_names),))
        
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    
    def update_resume(self, resume_id: int, name: str = None, email: str = None,
                     phone: str = None, address: str = None, linkedin: str = None,
                     github: str = None):
        """
        Update resume fields.
        
        Args:
            resume_id: Resume ID
            name: Updated name (optional)
            email: Updated email (optional)
            phone: Updated phone (optional)
            address: Updated address (optional)
            linkedin: Updated LinkedIn URL (optional)
            github: Updated GitHub URL (optional)
        """
        if not self.conn:
            self.connect()
        
        # Build dynamic UPDATE query based on provided fields
        updates = []
        values = []
        
        if name is not None:
            updates.append("name = ?")
            values.append(name)
        if email is not None:
            updates.append("email = ?")
            values.append(email)
        if phone is not None:
            updates.append("phone = ?")
            values.append(phone)
        if address is not None:
            updates.append("address = ?")
            values.append(address)
        if linkedin is not None:
            updates.append("linkedin = ?")
            values.append(linkedin)
        if github is not None:
            updates.append("github = ?")
            values.append(github)
        
        if not updates:
            return  # Nothing to update
        
        values.append(resume_id)
        query = f"UPDATE resumes SET {', '.join(updates)} WHERE id = ?"
        
        cursor = self.conn.cursor()
        cursor.execute(query, values)
        self.conn.commit()
    
    def delete_resume(self, resume_id: int) -> Optional[str]:
        """
        Delete a resume record and return file path for cleanup.
        Cascading delete will also remove related entries in resume_tags.
        
        Args:
            resume_id: Resume ID to delete
            
        Returns:
            File path if it exists, None otherwise
        """
        if not self.conn:
            self.connect()
        
        # Get file path before deleting
        cursor = self.conn.cursor()
        cursor.execute("SELECT file_path FROM resumes WHERE id = ?", (resume_id,))
        row = cursor.fetchone()
        file_path = row[0] if row and row[0] else None
        
        # Delete the resume record
        cursor.execute("DELETE FROM resumes WHERE id = ?", (resume_id,))
        self.conn.commit()
        
        return file_path
    
    # Tag management functions
    def get_or_create_tag(self, tag_name: str) -> int:
        """
        Get tag ID by name, or create tag if it doesn't exist.
        
        Args:
            tag_name: Tag name
            
        Returns:
            Tag ID
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        
        # Try to get existing tag
        cursor.execute("SELECT id FROM tags WHERE tag_name = ?", (tag_name,))
        row = cursor.fetchone()
        
        if row:
            return row[0]
        
        # Create new tag
        cursor.execute("INSERT INTO tags (tag_name) VALUES (?)", (tag_name,))
        self.conn.commit()
        return cursor.lastrowid
    
    def get_all_tags(self) -> list:
        """
        Get all tags.
        
        Returns:
            List of tag records as dictionaries
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM tags ORDER BY tag_name")
        rows = cursor.fetchall()
        
        return [dict(row) for row in rows]
    
    def get_tags_for_resume(self, resume_id: int) -> list:
        """
        Get all tags for a specific resume.
        
        Args:
            resume_id: Resume ID
            
        Returns:
            List of tag records as dictionaries
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT t.* FROM tags t
            INNER JOIN resume_tags rt ON t.id = rt.tag_id
            WHERE rt.resume_id = ?
            ORDER BY t.tag_name
        """, (resume_id,))
        
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    
    def add_tag_to_resume(self, resume_id: int, tag_id: int):
        """
        Add a tag to a resume.
        
        Args:
            resume_id: Resume ID
            tag_id: Tag ID
            
        Raises:
            sqlite3.IntegrityError: If tag is already assigned to resume
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO resume_tags (resume_id, tag_id)
            VALUES (?, ?)
        """, (resume_id, tag_id))
        self.conn.commit()
    
    def add_tag_by_name(self, resume_id: int, tag_name: str):
        """
        Add a tag to a resume by tag name.
        Creates tag if it doesn't exist.
        
        Args:
            resume_id: Resume ID
            tag_name: Tag name
        """
        tag_id = self.get_or_create_tag(tag_name)
        self.add_tag_to_resume(resume_id, tag_id)
    
    def remove_tag_from_resume(self, resume_id: int, tag_id: int):
        """
        Remove a tag from a resume.
        
        Args:
            resume_id: Resume ID
            tag_id: Tag ID
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("""
            DELETE FROM resume_tags
            WHERE resume_id = ? AND tag_id = ?
        """, (resume_id, tag_id))
        self.conn.commit()
    
    def remove_tag_by_name(self, resume_id: int, tag_name: str):
        """
        Remove a tag from a resume by tag name.
        
        Args:
            resume_id: Resume ID
            tag_name: Tag name
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute("""
            DELETE FROM resume_tags
            WHERE resume_id = ? 
            AND tag_id = (SELECT id FROM tags WHERE tag_name = ?)
        """, (resume_id, tag_name))
        self.conn.commit()
    
    def add_tag_to_multiple_resumes(self, resume_ids: list, tag_id: int):
        """
        Add a tag to multiple resumes.
        
        Args:
            resume_ids: List of resume IDs
            tag_id: Tag ID
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        for resume_id in resume_ids:
            cursor.execute("""
                INSERT OR IGNORE INTO resume_tags (resume_id, tag_id)
                VALUES (?, ?)
            """, (resume_id, tag_id))
        self.conn.commit()
    
    def add_tag_by_name_to_multiple(self, resume_ids: list, tag_name: str):
        """
        Add a tag to multiple resumes by tag name.
        Creates tag if it doesn't exist.
        
        Args:
            resume_ids: List of resume IDs
            tag_name: Tag name
        """
        tag_id = self.get_or_create_tag(tag_name)
        self.add_tag_to_multiple_resumes(resume_ids, tag_id)
    
    def remove_tag_from_multiple_resumes(self, resume_ids: list, tag_id: int):
        """
        Remove a tag from multiple resumes.
        
        Args:
            resume_ids: List of resume IDs
            tag_id: Tag ID
        """
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        for resume_id in resume_ids:
            cursor.execute("""
                DELETE FROM resume_tags
                WHERE resume_id = ? AND tag_id = ?
            """, (resume_id, tag_id))
        self.conn.commit()
    
    def get_resumes_with_tags(self, resume_ids: list = None) -> list:
        """
        Get resumes with their tags included.
        If resume_ids is provided, only return those resumes.
        
        Args:
            resume_ids: Optional list of resume IDs to filter by
            
        Returns:
            List of resume dictionaries with 'tags' key containing list of tags
        """
        if resume_ids:
            placeholders = ','.join(['?'] * len(resume_ids))
            query = f"""
                SELECT r.* FROM resumes r
                WHERE r.id IN ({placeholders})
                ORDER BY r.upload_date DESC
            """
            params = tuple(resume_ids)
        else:
            query = "SELECT * FROM resumes ORDER BY upload_date DESC"
            params = ()
        
        if not self.conn:
            self.connect()
        
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        resumes = []
        for row in rows:
            resume_dict = dict(row)
            resume_dict['tags'] = self.get_tags_for_resume(resume_dict['id'])
            resumes.append(resume_dict)
        
        return resumes


def init_database(db_path: str = "database/resumes.db"):
    """
    Initialize the database with schema.
    
    Args:
        db_path: Path to SQLite database file
    """
    db = Database(db_path)
    db.connect()
    db.initialize()
    db.close()
    return db


if __name__ == "__main__":
    # Initialize database when run directly
    print("Initializing database...")
    init_database()
    print("Database initialization complete!")

