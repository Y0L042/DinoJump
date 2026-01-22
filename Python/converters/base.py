from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class BaseConverter(ABC):
    """Abstract base class for all asset converters."""

    @abstractmethod
    def get_supported_extensions(self) -> List[str]:
        """
        Return list of file extensions this converter supports.
        Extensions should include the dot (e.g., ['.png', '.jpg'])
        """
        pass

    def can_convert(self, filepath: Path) -> bool:
        """Check if this converter can handle the given file."""
        ext = filepath.suffix.lower()
        return ext in self.get_supported_extensions()

    @abstractmethod
    def convert(self, source_path: Path) -> Dict[str, Any]:
        """
        Convert the source file and return conversion result.

        Returns:
            Dict containing:
                - 'data': bytes or array data to embed
                - 'metadata': format-specific metadata dict
                - 'success': bool indicating conversion success
                - 'error': optional error message if failed
        """
        pass

    @abstractmethod
    def get_asset_type(self) -> str:
        """Return AssetTypes enum value (e.g., 'IMAGE', 'AUDIO')."""
        pass

    @abstractmethod
    def get_asset_ext(self, filepath: Path) -> str:
        """Return AssetExt enum value (e.g., 'PNG', 'JPEG')."""
        pass

    def generate_header(self, name: str, conversion_result: Dict[str, Any],
                       source_info: Dict[str, Any]) -> str:
        """
        Generate C++ header file content.

        Args:
            name: Asset name (sanitized filename without extension)
            conversion_result: Result from convert() method
            source_info: Dict with 'source_path', 'mtime', 'size'

        Returns:
            Complete C++ header file content as string
        """
        data = conversion_result['data']
        metadata = conversion_result['metadata']

        # Sanitize name for C++ identifiers
        cpp_name = self._sanitize_cpp_name(name)
        guard = f"_ASSET_{cpp_name.upper()}_H_"

        # Format source info
        source_path = source_info['source_path']
        mtime_str = datetime.fromtimestamp(source_info['mtime']).strftime('%Y-%m-%d %H:%M:%S')
        size = source_info['size']
        generated_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # Start building header
        header = f"""// AUTO-GENERATED FILE - DO NOT MODIFY
// Source: {source_path}
// Last Modified: {mtime_str}
// Size: {size} bytes
// Generated: {generated_str}

#ifndef {guard}
#define {guard}

"""

        # Let subclass add the struct definition (includes its own asset type header)
        header += self._generate_struct(cpp_name, data, metadata)

        header += f"\n#endif /* {guard} */\n"

        return header

    @abstractmethod
    def _generate_struct(self, name: str, data: bytes, metadata: Dict[str, Any]) -> str:
        """
        Generate the C++ struct definition specific to this asset type.

        Args:
            name: Sanitized C++ identifier name
            data: Raw data bytes
            metadata: Format-specific metadata

        Returns:
            C++ struct definition as string
        """
        pass

    def _sanitize_cpp_name(self, name: str) -> str:
        """Convert filename to valid C++ identifier."""
        # Replace invalid characters with underscore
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

    def _format_byte_array(self, data: bytes, indent: str = "    ") -> str:
        """Format bytes as C++ array initializer with 16 bytes per line."""
        lines = []
        for i in range(0, len(data), 16):
            chunk = data[i:i+16]
            hex_values = ','.join(f'0x{b:02X}' for b in chunk)
            lines.append(f"{indent}{hex_values}")

        return ',\n'.join(lines)

    def _get_converter_name(self) -> str:
        """Get the converter class name for logging."""
        return self.__class__.__name__
