"""
Image Converter - Converts images (PNG, JPEG, BMP, GIF) to C++ headers.
"""

from pathlib import Path
from typing import Dict, List, Any, Tuple
from .base import BaseConverter

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class ImageConverter(BaseConverter):
    """Converter for image files."""

    def __init__(self):
        if not PIL_AVAILABLE:
            raise ImportError("Pillow library not installed. Install with: pip install Pillow")

    def get_supported_extensions(self) -> List[str]:
        return ['.png', '.jpg', '.jpeg', '.bmp', '.gif']

    def get_asset_type(self) -> str:
        return "IMAGE"

    def get_asset_ext(self, filepath: Path) -> str:
        """Map file extension to AssetExt enum value."""
        ext = filepath.suffix.lower()
        ext_map = {
            '.png': 'PNG',
            '.jpg': 'JPEG',
            '.jpeg': 'JPEG',
            '.bmp': 'BMP',
            '.gif': 'GIF'
        }
        return ext_map.get(ext, 'UNKNOWN')

    def _convert_to_rgb565(self, r: int, g: int, b: int, a: int = 255) -> bytes:
        """Convert RGBA values (0-255) to RGB565 little-endian bytes.
        If alpha is 0 (fully transparent), return black (0x0000).
        """
        # If pixel is fully transparent, return black (0x0000)
        if a == 0:
            return bytes([0x00, 0x00])
        
        # Convert to 5-6-5
        r5 = (r >> 3) & 0x1F
        g6 = (g >> 2) & 0x3F
        b5 = (b >> 3) & 0x1F
        
        # Pack into RGB565 (16-bit)
        rgb565 = (r5 << 11) | (g6 << 5) | b5
        
        # Return as little-endian bytes
        return bytes([rgb565 & 0xFF, (rgb565 >> 8) & 0xFF])

    def _get_pixel_rgba(self, img: Image.Image, x: int, y: int) -> Tuple[int, int, int, int]:
        """Get RGBA values from image pixel, handling different modes."""
        if img.mode == 'RGBA':
            return img.getpixel((x, y))
        elif img.mode == 'RGB':
            r, g, b = img.getpixel((x, y))
            return (r, g, b, 255)
        elif img.mode == 'L':  # Grayscale
            v = img.getpixel((x, y))
            return (v, v, v, 255)
        elif img.mode == 'LA':  # Grayscale with alpha
            v, a = img.getpixel((x, y))
            return (v, v, v, a)
        elif img.mode == 'P':  # Palette mode
            # Convert palette index to RGBA
            palette = img.getpalette()
            if palette:
                index = img.getpixel((x, y))
                if img.info.get('transparency') is not None:
                    # Image has transparency information
                    if index == img.info['transparency']:
                        return (0, 0, 0, 0)
                    else:
                        r = palette[index * 3]
                        g = palette[index * 3 + 1]
                        b = palette[index * 3 + 2]
                        return (r, g, b, 255)
                else:
                    r = palette[index * 3]
                    g = palette[index * 3 + 1]
                    b = palette[index * 3 + 2]
                    return (r, g, b, 255)
            return (0, 0, 0, 0)
        else:
            # Fallback for other modes
            try:
                rgb_img = img.convert('RGBA')
                return rgb_img.getpixel((x, y))
            except:
                return (0, 0, 0, 0)

    def convert(self, source_path: Path) -> Dict[str, Any]:
        """Convert image to RGB565 byte array with proper transparency handling."""
        try:
            # Open image
            img = Image.open(source_path)
            
            # Store original mode for transparency detection
            original_mode = img.mode
            
            # Convert to RGBA to preserve alpha channel information
            if img.mode != 'RGBA':
                if img.mode == 'P' and 'transparency' in img.info:
                    # Palette image with transparency - convert to RGBA
                    img = img.convert('RGBA')
                elif img.mode in ('LA', 'PA'):
                    # Grayscale with alpha
                    img = img.convert('RGBA')
                else:
                    # Convert to RGB first, then add alpha channel
                    img = img.convert('RGB')
                    # Add opaque alpha channel
                    alpha = Image.new('L', img.size, 255)
                    img.putalpha(alpha)
            
            width, height = img.size
            
            rgb565_data = bytearray()
            
            # Process each pixel
            for y in range(height):
                for x in range(width):
                    r, g, b, a = img.getpixel((x, y))
                    
                    # Convert to RGB565 with alpha handling
                    rgb565_bytes = self._convert_to_rgb565(r, g, b, a)
                    rgb565_data.extend(rgb565_bytes)
            
            metadata = {
                'width': width,
                'height': height,
                'dataSize': len(rgb565_data),
                'format': 'RGB565',
                'assetExt': self.get_asset_ext(source_path),
                'hasTransparency': original_mode in ('RGBA', 'LA', 'PA') or 
                                  (original_mode == 'P' and 'transparency' in img.info)
            }

            return {
                'data': bytes(rgb565_data),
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
        """Generate C++ struct for image asset."""
        width = metadata['width']
        height = metadata['height']
        data_size = metadata['dataSize']
        asset_ext = metadata.get('assetExt', 'PNG')
        has_transparency = metadata.get('hasTransparency', False)
        
        # Map asset extension to C++ enum value
        ext_map = {
            'PNG': 'ASSET_EXT_PNG',
            'JPEG': 'ASSET_EXT_JPEG',
            'BMP': 'ASSET_EXT_BMP',
            'GIF': 'ASSET_EXT_GIF',
            'UNKNOWN': 'ASSET_EXT_UNKNOWN'
        }
        asset_ext_enum = ext_map.get(asset_ext, 'ASSET_EXT_UNKNOWN')

        # Format byte array
        byte_array = self._format_byte_array(data)

        struct = f"""#include "assets/ImageAsset.h"

struct Asset_{name} : public ImageAsset {{
    Asset_{name}()
        :
            ImageAsset()
    {{
        assetType = ASSET_TYPE_IMAGE;
        assetExt = {asset_ext_enum};
        data = imageData;
        width = {width};
        height = {height};
        dataSize = {data_size};
        hasTransparency = {'true' if has_transparency else 'false'};
    }}

    const unsigned char* GetData() override {{
        return imageData;
    }}

private:
    static const unsigned char imageData[{data_size}];
}};

const unsigned char Asset_{name}::imageData[{data_size}] = {{
{byte_array}
}};
"""
        return struct