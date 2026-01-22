#!/usr/bin/env python3
"""
Asset Conversion Script

Intelligently converts media files from raw_assets/ to C++ headers in assets/.
Tracks changes and only reconverts when necessary.
"""

import sys
from pathlib import Path
from typing import List, Tuple

# Add current directory to path to import local modules
sys.path.insert(0, str(Path(__file__).parent))

from dirs import PROJECT_ROOT, ASSETS, RAW_ASSETS
from asset_database import AssetDatabase
from converters import get_registry


class AssetConversionStats:
    """Track conversion statistics."""

    def __init__(self):
        self.scanned = 0
        self.converted = 0
        self.skipped = 0
        self.failed = 0
        self.unsupported = 0
        self.failed_files: List[Tuple[str, str]] = []


def print_banner():
    """Print application banner."""
    print("=" * 60)
    print("Asset Converter v1.0")
    print("=" * 60)


def scan_raw_assets(raw_assets_dir: Path) -> List[Path]:
    """Recursively scan for all files in raw_assets directory."""
    if not raw_assets_dir.exists():
        print(f"Error: Directory not found: {raw_assets_dir}")
        return []

    files = []
    for item in raw_assets_dir.rglob('*'):
        if item.is_file():
            files.append(item)

    return files


def sanitize_asset_name(filepath: Path, raw_assets_dir: Path) -> str:
    """Generate sanitized asset name from file path."""
    # Get relative path from raw_assets
    try:
        rel_path = filepath.relative_to(raw_assets_dir)
    except ValueError:
        rel_path = filepath

    # Use stem (filename without extension)
    name = rel_path.stem

    # Remove special characters
    sanitized = ""
    for char in name:
        if char.isalnum() or char == '_':
            sanitized += char
        else:
            sanitized += '_'

    # Ensure doesn't start with digit
    if sanitized and sanitized[0].isdigit():
        sanitized = '_' + sanitized

    return sanitized if sanitized else "unnamed"


def get_output_path(asset_name: str, assets_dir: Path) -> Path:
    """Generate output header file path."""
    return assets_dir / f"Asset_{asset_name}.h"


def convert_file(source_path: Path, converter, database: AssetDatabase,
                raw_assets_dir: Path, assets_dir: Path) -> bool:
    """
    Convert a single file.

    Returns:
        True if conversion successful, False otherwise
    """
    # Generate asset name and output path
    asset_name = sanitize_asset_name(source_path, raw_assets_dir)
    output_path = get_output_path(asset_name, assets_dir)

    # Perform conversion
    print(f"  Converting: {source_path.name} -> {output_path.name}", end=" ")

    result = converter.convert(source_path)

    if not result['success']:
        print(f"FAILED")
        print(f"    Error: {result.get('error', 'Unknown error')}")
        return False

    # Generate header file
    source_info = database.get_source_info(source_path)
    header_content = converter.generate_header(asset_name, result, source_info)

    # Write header file
    try:
        # Ensure output directory exists
        assets_dir.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            f.write(header_content)

        # Update database
        database.update_entry(source_path, output_path)

        print("OK")
        return True

    except IOError as e:
        print(f"FAILED")
        print(f"    Error writing file: {e}")
        return False


def main():
    """Main conversion routine."""
    print_banner()

    # Initialize
    stats = AssetConversionStats()
    db_path = Path(__file__).parent / '.asset_db.json'
    database = AssetDatabase(db_path)

    print(f"\nProject Root: {PROJECT_ROOT}")
    print(f"Raw Assets:   {RAW_ASSETS}")
    print(f"Assets:       {ASSETS}")
    print(f"Database:     {db_path}")

    # Initialize converter registry
    print("\nInitializing converters...")
    registry = get_registry()

    print(f"Loaded {registry.get_converter_count()} converter(s)")

    # Show converter info
    for info in registry.get_converters_info():
        exts = ', '.join(info['extensions'])
        print(f"  - {info['name']}: {exts}")

    print(f"\nSupported formats: {', '.join(registry.list_supported_formats())}")

    # Scan raw assets
    print(f"\nScanning {RAW_ASSETS}...")
    source_files = scan_raw_assets(RAW_ASSETS)

    if not source_files:
        print("No files found in raw_assets directory")
        print("\nAdd media files to raw_assets/ to convert them")
        return

    print(f"Found {len(source_files)} file(s)\n")
    stats.scanned = len(source_files)

    # Process each file
    print("Processing files:")
    for source_file in source_files:
        # Get converter for this file
        converter = registry.get_converter_for_file(source_file)

        if converter is None:
            print(f"  Skipping: {source_file.name} (unsupported format)")
            stats.unsupported += 1
            continue

        # Check if conversion needed
        output_path = get_output_path(
            sanitize_asset_name(source_file, RAW_ASSETS),
            ASSETS
        )

        if not database.needs_conversion(source_file, output_path):
            print(f"  Skipping: {source_file.name} (unchanged)")
            stats.skipped += 1
            continue

        # Convert file
        success = convert_file(source_file, converter, database,
                              RAW_ASSETS, ASSETS)

        if success:
            stats.converted += 1
        else:
            stats.failed += 1
            stats.failed_files.append((str(source_file), "Conversion failed"))

    # Save database
    database.save()

    # Print summary
    print("\n" + "=" * 60)
    print("Conversion Summary")
    print("=" * 60)
    print(f"Files scanned:    {stats.scanned}")
    print(f"Converted:        {stats.converted}")
    print(f"Skipped:          {stats.skipped}")
    print(f"Unsupported:      {stats.unsupported}")
    print(f"Failed:           {stats.failed}")

    if stats.failed_files:
        print("\nFailed conversions:")
        for filepath, error in stats.failed_files:
            print(f"  - {filepath}: {error}")

    print("\nDone!")

    if stats.failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
