"""
Data Extractor Module for resume checker application.
Extracts structured data from resume text using regex patterns.
"""

import re
from typing import Dict, Optional


class DataExtractor:
    """Extracts structured data from resume text."""
    
    @staticmethod
    def extract_email(text: str) -> Optional[str]:
        """
        Extract email address from text.
        Uses multiple patterns to catch various email formats.
        
        Args:
            text: Resume text (raw text)
            
        Returns:
            Email address or None if not found
        """
        # First, try standard email patterns on the raw text
        email_patterns = [
            # Standard email pattern (most common)
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
            # Email with subdomain
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
            # Email pattern without word boundaries (in case email is at start/end of line)
            r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}',
        ]
        
        # Try each pattern on original text
        for pattern in email_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                email = matches[0].strip()
                # Basic validation
                if '@' in email and '.' in email.split('@')[1] and len(email) > 5:
                    return email
        
        # If no match, try handling emails with spaces (common PDF extraction issue)
        # Look for patterns like "email @ domain . com" or "email@ domain.com"
        spaced_email_patterns = [
            r'[A-Za-z0-9._%+-]+\s*@\s*[A-Za-z0-9.\-]+\s*\.\s*[A-Za-z]{2,}',
            r'[A-Za-z0-9._%+\-\s]+@[A-Za-z0-9.\-\s]+\.[A-Za-z\s]{2,}',
        ]
        
        for pattern in spaced_email_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                email = matches[0].strip()
                # Remove all spaces from the email
                email = email.replace(' ', '').replace('\n', '').replace('\t', '')
                # Validate
                if '@' in email and '.' in email.split('@')[1] and len(email) > 5:
                    return email
        
        # Try replacing common OCR misreadings
        # Replace common misread @ symbols
        text_with_fixed_at = text.replace('©', '@').replace('®', '@').replace('@', '@')
        for pattern in email_patterns[:2]:  # Use first two patterns
            matches = re.findall(pattern, text_with_fixed_at, re.IGNORECASE)
            if matches:
                email = matches[0].strip()
                if '@' in email and '.' in email.split('@')[1] and len(email) > 5:
                    return email
        
        return None
    
    @staticmethod
    def extract_phone(text: str) -> Optional[str]:
        """
        Extract phone number from text.
        Handles various formats: (123) 456-7890, 123-456-7890, 123.456.7890, etc.
        
        Args:
            text: Resume text
            
        Returns:
            Phone number or None if not found
        """
        # Phone patterns covering various formats
        phone_patterns = [
            r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # (123) 456-7890, 123-456-7890, etc.
            r'\+\d{1,3}[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # International format
            r'\d{10}',  # 10 consecutive digits
        ]
        
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            if matches:
                return matches[0]  # Return first match
        return None
    
    @staticmethod
    def extract_linkedin(text: str) -> Optional[str]:
        """
        Extract LinkedIn URL from text.
        
        Args:
            text: Resume text
            
        Returns:
            LinkedIn URL or None if not found
        """
        # LinkedIn URL patterns - using non-capturing groups and search() instead of findall()
        linkedin_patterns = [
            r'https?://(?:www\.)?linkedin\.com/in/[\w-]+(?:/)?',  # Full URL with protocol
            r'linkedin\.com/in/[\w-]+(?:/)?',  # Without protocol
            r'linkedin\.com/profile/view\?id=[\w-]+',  # Old profile format
            r'linkedin\.com/pub/[\w/-]+',  # Public profile format
        ]
        
        for pattern in linkedin_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                url = match.group(0)
                # Clean up trailing slashes
                url = url.rstrip('/')
                # Ensure it starts with http:// or https://
                if not url.startswith('http'):
                    url = 'https://' + url
                return url
        return None
    
    @staticmethod
    def extract_github(text: str) -> Optional[str]:
        """
        Extract GitHub URL from text.
        
        Args:
            text: Resume text
            
        Returns:
            GitHub URL or None if not found
        """
        # GitHub URL patterns - using non-capturing groups and search() instead of findall()
        github_patterns = [
            r'https?://(?:www\.)?github\.com/[\w-]+(?:/)?',  # Full URL with protocol
            r'github\.com/[\w-]+(?:/)?',  # Without protocol
            r'github\.com/[\w-]+/[\w-]+',  # Repository format (github.com/username/repo)
        ]
        
        for pattern in github_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                url = match.group(0)
                # Clean up trailing slashes
                url = url.rstrip('/')
                # Ensure it starts with http:// or https://
                if not url.startswith('http'):
                    url = 'https://' + url
                return url
        return None
    
    @staticmethod
    def extract_name(text: str) -> Optional[str]:
        """
        Extract name from resume text.
        Typically found at the top of the resume.
        This is a basic implementation - names are difficult to extract reliably.
        
        Args:
            text: Resume text
            
        Returns:
            Name or None if not found
        """
        # Get first few lines (name is usually at the top)
        lines = text.split('\n')[:5]
        first_line = lines[0].strip() if lines else ""
        
        # Basic heuristic: if first line is short (likely a name) and contains letters
        if first_line and len(first_line) < 50 and re.match(r'^[A-Za-z\s\.-]+$', first_line):
            # Check if it looks like a name (2-4 words, mostly letters)
            words = first_line.split()
            if 2 <= len(words) <= 4:
                return first_line
        
        return None
    
    @staticmethod
    def extract_address(text: str) -> Optional[str]:
        """
        Extract physical address from text.
        This is a basic implementation - addresses are complex to extract.
        
        Args:
            text: Resume text
            
        Returns:
            Address or None if not found
        """
        # Common address patterns
        # Look for patterns like "123 Main St, City, State 12345" or similar
        address_patterns = [
            r'\d+\s+[\w\s]+(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Boulevard|Blvd|Way|Court|Ct|Place|Pl)[,\s]+[\w\s]+(?:,\s*)?[A-Z]{2}\s+\d{5}',
            r'\d+\s+[\w\s]+,?\s+[\w\s]+,?\s+[A-Z]{2}\s+\d{5}',
        ]
        
        # Also look for lines that contain common address indicators
        lines = text.split('\n')
        for i, line in enumerate(lines[:10]):  # Check first 10 lines
            line = line.strip()
            # Check if line contains address-like patterns
            if re.search(r'\d+.*(Street|St|Avenue|Ave|Road|Rd|City|State|Zip)', line, re.IGNORECASE):
                return line
            # Check for zip code pattern
            if re.search(r'\b\d{5}(-\d{4})?\b', line):
                # Get surrounding context
                if i > 0:
                    return f"{lines[i-1].strip()}, {line}"
                return line
        
        return None
    
    @staticmethod
    def check_suspicious_keywords(text: str, keywords_file: str = 'suspicious_keywords.json') -> list:
        """
        Check if resume text contains any suspicious keywords.
        
        Args:
            text: Resume text
            keywords_file: Path to JSON file containing suspicious keywords
            
        Returns:
            List of suspicious keywords found in the text
        """
        import json
        import os
        
        found_keywords = []
        
        # Load keywords from config file
        if not os.path.exists(keywords_file):
            return found_keywords
        
        try:
            with open(keywords_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                keywords = config.get('keywords', [])
                case_sensitive = config.get('case_sensitive', False)
            
            # Check each keyword
            search_text = text if case_sensitive else text.lower()
            for keyword in keywords:
                search_keyword = keyword if case_sensitive else keyword.lower()
                if search_keyword in search_text:
                    found_keywords.append(keyword)
        
        except Exception as e:
            print(f"Error loading suspicious keywords: {str(e)}")
        
        return found_keywords
    
    @staticmethod
    def extract_all(text: str) -> Dict[str, Optional[str]]:
        """
        Extract all available data from resume text.
        
        Args:
            text: Resume text
            
        Returns:
            Dictionary with extracted fields:
                - name
                - email
                - phone
                - address
                - linkedin
                - github
        """
        return {
            'name': DataExtractor.extract_name(text),
            'email': DataExtractor.extract_email(text),
            'phone': DataExtractor.extract_phone(text),
            'address': DataExtractor.extract_address(text),
            'linkedin': DataExtractor.extract_linkedin(text),
            'github': DataExtractor.extract_github(text),
        }

