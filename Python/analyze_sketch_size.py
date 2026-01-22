#!/usr/bin/env python3
"""
ESP32 Sketch Size Analyzer
Analyzes .elf files to show what's consuming your flash memory
"""

import subprocess
import sys
import re
from pathlib import Path
from collections import defaultdict

def find_elf_file(search_path=None):
    """Find the most recent .elf file"""
    if search_path:
        elf_files = list(Path(search_path).rglob("*.elf"))
    else:
        # Search common Arduino build locations
        temp_dir = Path.home() / "AppData" / "Local" / "Temp"
        elf_files = list(temp_dir.rglob("Terminal*.elf"))

    if not elf_files:
        return None

    # Return most recently modified
    return max(elf_files, key=lambda p: p.stat().st_mtime)

def get_toolchain_prefix():
    """Try to find the ESP32 toolchain"""
    possible_names = [
        "xtensa-esp32s3-elf-nm",
        "xtensa-esp32-elf-nm",
        "~/.platformio/packages/toolchain-xtensa-esp32s3/bin/xtensa-esp32s3-elf-nm"
    ]

    for name in possible_names:
        try:
            result = subprocess.run([name, "--version"],
                                    capture_output=True,
                                    text=True,
                                    timeout=5)
            if result.returncode == 0:
                return name.replace("-nm", "")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            continue

    return None

def analyze_symbols(elf_file, toolchain_prefix):
    """Analyze symbol sizes using nm"""
    nm_cmd = f"{toolchain_prefix}-nm"

    print(f"\n🔍 Analyzing {elf_file.name}...\n")

    # Get symbol sizes
    result = subprocess.run(
        [nm_cmd, "--print-size", "--size-sort", "--radix=d", str(elf_file)],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print(f"Error running nm: {result.stderr}")
        return None

    symbols = []
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 4:
            try:
                addr = int(parts[0])
                size = int(parts[1])
                sym_type = parts[2]
                name = ' '.join(parts[3:])
                symbols.append({
                    'address': addr,
                    'size': size,
                    'type': sym_type,
                    'name': name
                })
            except ValueError:
                continue

    return symbols

def categorize_symbols(symbols):
    """Categorize symbols by library/component"""
    categories = defaultdict(int)

    for sym in symbols:
        name = sym['name']
        size = sym['size']

        # Categorize based on symbol name patterns
        if 'std::' in name or 'std::__' in name:
            categories['C++ Standard Library'] += size
        elif 'Arduino' in name or 'arduino' in name:
            categories['Arduino Core'] += size
        elif 'WiFi' in name or 'wifi' in name:
            categories['WiFi'] += size
        elif 'Stream' in name or 'Print' in name:
            categories['Stream/Print'] += size
        elif 'String' in name:
            categories['String'] += size
        elif 'Serial' in name:
            categories['Serial'] += size
        elif 'GFX' in name or 'Grafix' in name or 'Canvas' in name:
            categories['Graphics Library'] += size
        elif 'Touch' in name:
            categories['Touch Library'] += size
        elif name.startswith('_Z'):  # Mangled C++ names
            categories['C++ Code'] += size
        else:
            categories['Other'] += size

    return categories

def print_section_sizes(elf_file, toolchain_prefix):
    """Print memory sections using size tool"""
    size_cmd = f"{toolchain_prefix}-size"

    result = subprocess.run(
        [size_cmd, "-A", str(elf_file)],
        capture_output=True,
        text=True
    )

    if result.returncode == 0:
        print("📊 Memory Sections:")
        print("=" * 60)
        print(result.stdout)

    result = subprocess.run(
        [size_cmd, str(elf_file)],
        capture_output=True,
        text=True
    )

    if result.returncode == 0:
        print("\n📈 Summary:")
        print("=" * 60)
        print(result.stdout)

def main():
    print("=" * 60)
    print("ESP32 Sketch Size Analyzer")
    print("=" * 60)

    # Find .elf file
    elf_path = sys.argv[1] if len(sys.argv) > 1 else None
    elf_file = Path(elf_path) if elf_path else find_elf_file()

    if not elf_file or not elf_file.exists():
        print("\n❌ Error: Could not find .elf file")
        print("\nTo use this tool:")
        print("1. Compile your sketch with Arduino IDE")
        print("2. Enable 'Show verbose output during compilation' in Preferences")
        print("3. Look for the .elf file path in the build output")
        print("4. Run: python analyze_sketch_size.py <path-to-elf-file>")
        return 1

    # Find toolchain
    toolchain = get_toolchain_prefix()
    if not toolchain:
        print("\n❌ Error: Could not find ESP32 toolchain")
        print("\nMake sure ESP32 board support is installed in Arduino IDE")
        print("or PlatformIO packages are available")
        return 1

    print(f"\n✅ Found toolchain: {toolchain}")
    print(f"✅ Found ELF file: {elf_file}")

    # Print section sizes
    print_section_sizes(elf_file, toolchain)

    # Analyze symbols
    symbols = analyze_symbols(elf_file, toolchain)
    if not symbols:
        return 1

    # Sort by size
    symbols.sort(key=lambda x: x['size'], reverse=True)

    print("\n🔥 Top 20 Largest Symbols:")
    print("=" * 60)
    print(f"{'Size (bytes)':<15} {'Type':<5} {'Symbol Name'}")
    print("-" * 60)

    for sym in symbols[:20]:
        # Truncate long symbol names
        name = sym['name']
        if len(name) > 80:
            name = name[:77] + "..."
        print(f"{sym['size']:<15,} {sym['type']:<5} {name}")

    # Categorize
    categories = categorize_symbols(symbols)

    print("\n📦 Size by Category:")
    print("=" * 60)
    sorted_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)

    total_size = sum(categories.values())
    for category, size in sorted_categories:
        percentage = (size / total_size * 100) if total_size > 0 else 0
        print(f"{category:<30} {size:>10,} bytes ({percentage:>5.1f}%)")

    print("\n" + "=" * 60)
    print(f"{'Total Analyzed:':<30} {total_size:>10,} bytes")
    print("=" * 60)

    return 0

if __name__ == "__main__":
    sys.exit(main())
