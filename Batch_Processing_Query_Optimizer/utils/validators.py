"""
Input Validation Utilities
"""
import re
from pathlib import Path
from typing import Tuple


def validate_excel_file(file_path: str, max_size_mb: int = 200) -> Tuple[bool, str]:
    """
    Validate uploaded Excel file
    
    Args:
        file_path: Path to Excel file
        max_size_mb: Maximum file size in MB
        
    Returns:
        (is_valid, error_message)
    """
    path = Path(file_path)
    
    if not path.exists():
        return False, "File does not exist"
    
    if path.suffix.lower() not in ['.xlsx', '.xls']:
        return False, "File must be Excel format (.xlsx or .xls)"
    
    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > max_size_mb:
        return False, f"File size ({size_mb:.1f} MB) exceeds limit ({max_size_mb} MB)"
    
    return True, ""


def sanitize_sql_query(query: str) -> str:
    """
    Basic SQL query sanitization
    
    Args:
        query: SQL query string
        
    Returns:
        Sanitized query
    """
    if not query:
        return ""
    
    query = query.strip()
    query = re.sub(r'\s+', ' ', query)
    
    return query
