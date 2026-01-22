"""
Asset Converter Registry System

Auto-discovers and registers all converter plugins in this directory.
"""

import sys
import importlib
import inspect
from pathlib import Path
from typing import Dict, List, Optional
from .base import BaseConverter


class ConverterRegistry:
    """Registry for auto-discovering and managing asset converters."""

    def __init__(self):
        self.converters: List[BaseConverter] = []
        self.extension_map: Dict[str, BaseConverter] = {}
        self._discover_converters()

    def _discover_converters(self):
        """Auto-discover all converter classes in this package."""
        converters_dir = Path(__file__).parent

        # Find all .py files except __init__ and base
        converter_files = [
            f for f in converters_dir.glob('*.py')
            if f.stem not in ['__init__', 'base'] and not f.stem.startswith('_')
        ]

        for converter_file in converter_files:
            module_name = f"converters.{converter_file.stem}"
            try:
                # Import the module
                module = importlib.import_module(module_name)

                # Find all classes that inherit from BaseConverter
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if (issubclass(obj, BaseConverter) and
                        obj is not BaseConverter and
                        obj.__module__ == module_name):

                        # Instantiate the converter
                        try:
                            converter = obj()
                            self._register_converter(converter)
                        except Exception as e:
                            print(f"Warning: Failed to instantiate {name}: {e}")

            except ImportError as e:
                print(f"Warning: Could not import {module_name}: {e}")
                print(f"  Some converters may not be available due to missing dependencies")
            except Exception as e:
                print(f"Warning: Error loading converter from {converter_file}: {e}")

    def _register_converter(self, converter: BaseConverter):
        """Register a converter and map its supported extensions."""
        self.converters.append(converter)

        for ext in converter.get_supported_extensions():
            ext_lower = ext.lower()
            if ext_lower in self.extension_map:
                print(f"Warning: Extension {ext} already registered, overwriting")
            self.extension_map[ext_lower] = converter

    def get_converter_for_file(self, filepath: Path) -> Optional[BaseConverter]:
        """Get the appropriate converter for a file, or None if unsupported."""
        ext = filepath.suffix.lower()
        return self.extension_map.get(ext)

    def list_supported_formats(self) -> List[str]:
        """Return sorted list of all supported file extensions."""
        return sorted(self.extension_map.keys())

    def get_converter_count(self) -> int:
        """Return the number of registered converters."""
        return len(self.converters)

    def get_converters_info(self) -> List[Dict[str, any]]:
        """Get information about all registered converters."""
        info = []
        for converter in self.converters:
            info.append({
                'name': converter.__class__.__name__,
                'extensions': converter.get_supported_extensions(),
                'asset_type': converter.get_asset_type()
            })
        return info


# Global registry instance
_registry = None


def get_registry() -> ConverterRegistry:
    """Get the global converter registry instance."""
    global _registry
    if _registry is None:
        _registry = ConverterRegistry()
    return _registry
