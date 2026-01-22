"""
Sprite Converter - Converts Aseprite sprite files to C++ headers.
Note: This is a basic implementation. For full Aseprite support,
consider using the Aseprite command-line tool to export to PNG first.
"""

from pathlib import Path
from typing import Dict, List, Any
from .base import BaseConverter


class SpriteConverter(BaseConverter):
    """
    Converter for Aseprite sprite files.

    Note: This converter currently just reads the raw file bytes.
    For better support, export Aseprite files to PNG/sprite sheets first,
    or use Aseprite CLI: aseprite -b file.aseprite --save-as output.png
    """

    def get_supported_extensions(self) -> List[str]:
        return ['.aseprite', '.ase']

    def get_asset_type(self) -> str:
        return "SPRITE"

    def get_asset_ext(self, filepath: Path) -> str:
        return "ASEPRITE"

    def convert(self, source_path: Path) -> Dict[str, Any]:
        """
        Read Aseprite file as raw bytes.

        For production use, consider:
        1. Using Aseprite CLI to export to PNG
        2. Using a proper Aseprite parser library
        3. Pre-converting files to sprite sheets
        """
        try:
            # Read raw file bytes
            with open(source_path, 'rb') as f:
                data = f.read()

            # Basic metadata (limited without proper parser)
            metadata = {
                'dataSize': len(data),
                'frameCount': 1,  # Unknown without parsing
                'frameWidth': 0,  # Unknown without parsing
                'frameHeight': 0,  # Unknown without parsing
                'note': 'Raw Aseprite file - consider exporting to PNG first'
            }

            return {
                'data': data,
                'metadata': metadata,
                'success': True
            }

        except Exception as e:
            return {
                'data': b'',
                'metadata': {},
                'success': False,
                'error': str(e)
            }

    def _generate_struct(self, name: str, data: bytes, metadata: Dict[str, Any]) -> str:
        """Generate C++ struct for sprite asset."""
        data_size = metadata['dataSize']
        frame_count = metadata['frameCount']
        frame_width = metadata['frameWidth']
        frame_height = metadata['frameHeight']

        # Format byte array
        byte_array = self._format_byte_array(data)

        struct = f"""#include "assets/SpriteAsset.h"

struct Asset_{name} : public SpriteAsset {{
    // Note: {metadata.get('note', 'Raw sprite data')}

    Asset_{name}()
        :
            SpriteAsset()
    {{
        assetType = ASSET_TYPE_SPRITE;
        assetExt = ASSET_EXT_ASEPRITE;
        data = spriteData;
        frameWidth = {frame_width};
        frameHeight = {frame_height};
        frameCount = {frame_count};
        dataSize = {data_size};
    }}

    const unsigned char* GetData() override {{
        return spriteData;
    }}

    const unsigned char* GetFrame(int index) override {{
        if (index >= frameCount) return nullptr;
        // Frame access logic depends on sprite format
        return spriteData;  // Placeholder
    }}

private:
    static const unsigned char spriteData[{data_size}];
}};

const unsigned char Asset_{name}::spriteData[{data_size}] = {{
{byte_array}
}};
"""
        return struct
