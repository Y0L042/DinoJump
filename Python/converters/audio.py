"""
Audio Converter - Converts audio files (WAV, MP3, OGG) to C++ headers.
"""

from pathlib import Path
from typing import Dict, List, Any
import struct
from .base import BaseConverter

try:
    import wave
    WAVE_AVAILABLE = True
except ImportError:
    WAVE_AVAILABLE = False

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False


class AudioConverter(BaseConverter):
    """Converter for audio files."""

    def __init__(self):
        if not WAVE_AVAILABLE:
            raise ImportError("wave library not available")

    def get_supported_extensions(self) -> List[str]:
        extensions = ['.wav']
        if PYDUB_AVAILABLE:
            extensions.extend(['.mp3', '.ogg'])
        return extensions

    def get_asset_type(self) -> str:
        return "AUDIO"

    def get_asset_ext(self, filepath: Path) -> str:
        """Map file extension to AssetExt enum value."""
        ext = filepath.suffix.lower()
        ext_map = {
            '.wav': 'WAV',
            '.mp3': 'MP3',
            '.ogg': 'OGG'
        }
        return ext_map.get(ext, 'UNKNOWN')

    def convert(self, source_path: Path) -> Dict[str, Any]:
        """Convert audio to PCM sample array."""
        try:
            ext = source_path.suffix.lower()

            if ext == '.wav':
                return self._convert_wav(source_path)
            elif ext in ['.mp3', '.ogg'] and PYDUB_AVAILABLE:
                return self._convert_with_pydub(source_path)
            else:
                return {
                    'data': b'',
                    'metadata': {},
                    'success': False,
                    'error': f'Unsupported format or missing pydub: {ext}'
                }

        except Exception as e:
            return {
                'data': b'',
                'metadata': {},
                'success': False,
                'error': str(e)
            }

    def _convert_wav(self, source_path: Path) -> Dict[str, Any]:
        """Convert WAV file to raw PCM data."""
        with wave.open(str(source_path), 'rb') as wav:
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            frame_rate = wav.getframerate()
            n_frames = wav.getnframes()

            # Read all frames
            audio_data = wav.readframes(n_frames)

            duration = n_frames / float(frame_rate)
            bits_per_sample = sample_width * 8

            metadata = {
                'sampleRate': frame_rate,
                'channels': channels,
                'bitsPerSample': bits_per_sample,
                'dataSize': len(audio_data),
                'duration': duration
            }

            return {
                'data': audio_data,
                'metadata': metadata,
                'success': True
            }

    def _convert_with_pydub(self, source_path: Path) -> Dict[str, Any]:
        """Convert MP3/OGG using pydub."""
        audio = AudioSegment.from_file(str(source_path))

        # Get raw data
        audio_data = audio.raw_data

        metadata = {
            'sampleRate': audio.frame_rate,
            'channels': audio.channels,
            'bitsPerSample': audio.sample_width * 8,
            'dataSize': len(audio_data),
            'duration': len(audio) / 1000.0  # pydub uses milliseconds
        }

        return {
            'data': audio_data,
            'metadata': metadata,
            'success': True
        }

    def _generate_struct(self, name: str, data: bytes, metadata: Dict[str, Any]) -> str:
        """Generate C++ struct for audio asset."""
        sample_rate = metadata['sampleRate']
        channels = metadata['channels']
        bits_per_sample = metadata['bitsPerSample']
        data_size = metadata['dataSize']
        duration = metadata['duration']

        # Format byte array
        byte_array = self._format_byte_array(data)

        struct = f"""#include "assets/AudioAsset.h"

struct Asset_{name} : public AudioAsset {{
    Asset_{name}()
        :
            AudioAsset()
    {{
        assetType = ASSET_TYPE_AUDIO;
        assetExt = ASSET_EXT_WAV;  // Note: May need manual adjustment
        data = audioData;
        sampleRate = {sample_rate};
        channels = {channels};
        bitsPerSample = {bits_per_sample};
        dataSize = {data_size};
        duration = {duration:.3f}f;
    }}

    const unsigned char* GetData() override {{
        return audioData;
    }}

private:
    static const unsigned char audioData[{data_size}];
}};

const unsigned char Asset_{name}::audioData[{data_size}] = {{
{byte_array}
}};
"""
        return struct
