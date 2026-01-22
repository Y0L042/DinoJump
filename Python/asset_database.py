"""
Asset Database for tracking converted files and detecting changes.
"""

import json
import hashlib
from pathlib import Path
from typing import Dict, Optional, Any
from datetime import datetime


class AssetDatabase:
    """Manages tracking of asset conversions and change detection."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.data: Dict[str, Dict[str, Any]] = {}
        self.load()

    def load(self):
        """Load database from JSON file."""
        if self.db_path.exists():
            try:
                with open(self.db_path, 'r') as f:
                    self.data = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                print(f"Warning: Could not load database: {e}")
                print("Starting with empty database")
                self.data = {}
        else:
            self.data = {}

    def save(self):
        """Save database to JSON file."""
        try:
            # Ensure parent directory exists
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

            with open(self.db_path, 'w') as f:
                json.dump(self.data, f, indent=2)
        except IOError as e:
            print(f"Error: Could not save database: {e}")

    def get_entry(self, source_path: Path) -> Optional[Dict[str, Any]]:
        """Get database entry for a source file."""
        key = str(source_path)
        return self.data.get(key)

    def needs_conversion(self, source_path: Path, output_path: Path) -> bool:
        """
        Check if a file needs conversion.

        Returns True if:
        - File not in database (new file)
        - mtime changed
        - size changed
        - hash changed
        - output file missing
        """
        if not source_path.exists():
            return False

        # Check if output exists
        if not output_path.exists():
            return True

        # Get current file stats
        stat = source_path.stat()
        current_mtime = stat.st_mtime
        current_size = stat.st_size

        # Get database entry
        entry = self.get_entry(source_path)

        if entry is None:
            # New file
            return True

        # Compare mtime
        if entry.get('mtime') != current_mtime:
            return True

        # Compare size
        if entry.get('size') != current_size:
            return True

        # Compare hash if available
        stored_hash = entry.get('hash')
        if stored_hash:
            current_hash = self._compute_hash(source_path)
            if current_hash != stored_hash:
                return True

        return False

    def update_entry(self, source_path: Path, output_path: Path):
        """Update database entry after successful conversion."""
        if not source_path.exists():
            return

        stat = source_path.stat()

        entry = {
            'source_path': str(source_path),
            'output_path': str(output_path),
            'mtime': stat.st_mtime,
            'size': stat.st_size,
            'hash': self._compute_hash(source_path),
            'converted_at': datetime.now().isoformat()
        }

        key = str(source_path)
        self.data[key] = entry

    def get_source_info(self, source_path: Path) -> Dict[str, Any]:
        """Get source file information for header generation."""
        stat = source_path.stat()
        return {
            'source_path': str(source_path),
            'mtime': stat.st_mtime,
            'size': stat.st_size
        }

    def _compute_hash(self, filepath: Path) -> str:
        """Compute MD5 hash of file contents."""
        md5 = hashlib.md5()
        try:
            with open(filepath, 'rb') as f:
                # Read in chunks to handle large files
                for chunk in iter(lambda: f.read(8192), b''):
                    md5.update(chunk)
            return md5.hexdigest()
        except IOError:
            return ""

    def remove_entry(self, source_path: Path):
        """Remove an entry from the database."""
        key = str(source_path)
        if key in self.data:
            del self.data[key]

    def get_all_entries(self) -> Dict[str, Dict[str, Any]]:
        """Get all database entries."""
        return self.data.copy()

    def entry_count(self) -> int:
        """Get number of entries in database."""
        return len(self.data)
