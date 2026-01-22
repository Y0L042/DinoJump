"""
Video Converter - Extracts frames from video files (MP4, AVI, MOV).
"""

from pathlib import Path
from typing import Dict, List, Any
from .base import BaseConverter

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


class VideoConverter(BaseConverter):
    """Converter for video files - extracts key frames."""

    def __init__(self):
        if not CV2_AVAILABLE:
            raise ImportError("opencv-python not installed. Install with: pip install opencv-python")

    def get_supported_extensions(self) -> List[str]:
        return ['.mp4', '.avi', '.mov']

    def get_asset_type(self) -> str:
        return "VIDEO"

    def get_asset_ext(self, filepath: Path) -> str:
        """Map file extension to AssetExt enum value."""
        ext = filepath.suffix.lower()
        ext_map = {
            '.mp4': 'MP4',
            '.avi': 'AVI',
            '.mov': 'MOV'
        }
        return ext_map.get(ext, 'UNKNOWN')

    def convert(self, source_path: Path) -> Dict[str, Any]:
        """Extract first frame from video."""
        try:
            # Open video
            cap = cv2.VideoCapture(str(source_path))

            if not cap.isOpened():
                return {
                    'data': b'',
                    'metadata': {},
                    'success': False,
                    'error': 'Could not open video file'
                }

            # Get video properties
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = frame_count / fps if fps > 0 else 0

            # Read first frame
            ret, frame = cap.read()
            cap.release()

            if not ret:
                return {
                    'data': b'',
                    'metadata': {},
                    'success': False,
                    'error': 'Could not read video frame'
                }

            # Convert BGR to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Convert to bytes
            frame_data = frame_rgb.tobytes()

            metadata = {
                'width': width,
                'height': height,
                'fps': fps,
                'frameCount': frame_count,
                'duration': duration,
                'dataSize': len(frame_data),
                'extractedFrames': 1
            }

            return {
                'data': frame_data,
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
        """Generate C++ struct for video asset (first frame)."""
        width = metadata['width']
        height = metadata['height']
        fps = metadata['fps']
        frame_count = metadata['frameCount']
        duration = metadata['duration']
        data_size = metadata['dataSize']

        # Format byte array
        byte_array = self._format_byte_array(data)

        struct = f"""#include "assets/VideoAsset.h"

struct Asset_{name} : public VideoAsset {{
    // Note: Only first frame is embedded

    Asset_{name}()
        :
            VideoAsset()
    {{
        assetType = ASSET_TYPE_VIDEO;
        assetExt = ASSET_EXT_MP4;  // Note: May need manual adjustment
        data = frameData;
        width = {width};
        height = {height};
        fps = {fps:.2f}f;
        frameCount = {frame_count};
        duration = {duration:.3f}f;
        dataSize = {data_size};
    }}

    const unsigned char* GetData() override {{
        return frameData;
    }}

private:
    static const unsigned char frameData[{data_size}];
}};

const unsigned char Asset_{name}::frameData[{data_size}] = {{
{byte_array}
}};
"""
        return struct
