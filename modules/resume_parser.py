"""
Resume Parser Module for resume checker application.
Extracts text from PDF and DOC/DOCX files.
"""

import os
from typing import Optional


class ResumeParser:
    """Parser for extracting text from resume files."""
    
    @staticmethod
    def extract_text_from_pdf(file_path: str) -> Optional[str]:
        """
        Extract text from PDF file.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text as string, or None if error
        """
        try:
            import PyPDF2
            
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            
            return text.strip()
        except Exception as e:
            print(f"Error extracting text from PDF {file_path}: {str(e)}")
            return None
    
    @staticmethod
    def extract_text_from_docx(file_path: str) -> Optional[str]:
        """
        Extract text from DOCX file.
        
        Args:
            file_path: Path to DOCX file
            
        Returns:
            Extracted text as string, or None if error
        """
        try:
            from docx import Document
            
            doc = Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            
            return text.strip()
        except Exception as e:
            print(f"Error extracting text from DOCX {file_path}: {str(e)}")
            return None
    
    @staticmethod
    def extract_text_from_doc(file_path: str) -> Optional[str]:
        """
        Extract text from DOC file (older format).
        Note: This is a basic implementation. For production, consider using
        python-docx2txt or textract library for better DOC support.
        
        Args:
            file_path: Path to DOC file
            
        Returns:
            Extracted text as string, or None if error
        """
        # For older DOC files, python-docx might not work
        # We'll attempt basic parsing, but DOC support is limited
        # In production, you might want to use textract or convert DOC to DOCX first
        try:
            from docx import Document
            # Try as DOCX first (sometimes old .doc files can be opened)
            doc = Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text.strip()
        except Exception as e:
            print(f"Error extracting text from DOC {file_path}: {str(e)}")
            print("Note: Older .doc format has limited support. Consider converting to .docx")
            return None
    
    @staticmethod
    def parse(file_path: str) -> Optional[str]:
        """
        Parse resume file and extract text.
        Automatically detects file type based on extension.
        
        Args:
            file_path: Path to resume file
            
        Returns:
            Extracted text as string, or None if error
        """
        if not os.path.exists(file_path):
            print(f"File not found: {file_path}")
            return None
        
        file_ext = os.path.splitext(file_path)[1].lower()
        
        if file_ext == '.pdf':
            return ResumeParser.extract_text_from_pdf(file_path)
        elif file_ext == '.docx':
            return ResumeParser.extract_text_from_docx(file_path)
        elif file_ext == '.doc':
            return ResumeParser.extract_text_from_doc(file_path)
        else:
            print(f"Unsupported file type: {file_ext}")
            return None
    
    @staticmethod
    def parse_from_bytes(content: bytes, file_extension: str) -> Optional[str]:
        """
        Parse resume from bytes content.
        Useful when file is already in memory.
        
        Args:
            content: File content as bytes
            file_extension: File extension (e.g., '.pdf', '.docx')
            
        Returns:
            Extracted text as string, or None if error
        """
        import tempfile
        
        # Create temporary file
        suffix = file_extension if file_extension.startswith('.') else f'.{file_extension}'
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        try:
            # Parse the temporary file
            text = ResumeParser.parse(tmp_path)
        finally:
            # Clean up temporary file
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        
        return text

