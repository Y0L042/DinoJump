"""
3D Model Converter - Converts 3D models (GLB, GLTF, OBJ) to C++ headers.
"""

from pathlib import Path
from typing import Dict, List, Any
import struct
from .base import BaseConverter

try:
    import trimesh
    TRIMESH_AVAILABLE = True
except ImportError:
    TRIMESH_AVAILABLE = False


class ModelConverter(BaseConverter):
    """Converter for 3D model files."""

    def __init__(self):
        if not TRIMESH_AVAILABLE:
            raise ImportError("trimesh not installed. Install with: pip install trimesh")

    def get_supported_extensions(self) -> List[str]:
        return ['.glb', '.gltf', '.obj']

    def get_asset_type(self) -> str:
        return "MODEL"

    def get_asset_ext(self, filepath: Path) -> str:
        """Map file extension to AssetExt enum value."""
        ext = filepath.suffix.lower()
        ext_map = {
            '.glb': 'GLB',
            '.gltf': 'GLTF',
            '.obj': 'OBJ'
        }
        return ext_map.get(ext, 'UNKNOWN')

    def convert(self, source_path: Path) -> Dict[str, Any]:
        """Convert 3D model to vertex/normal/UV data."""
        try:
            # Load mesh
            mesh = trimesh.load(str(source_path))

            # Handle scene vs single mesh
            if isinstance(mesh, trimesh.Scene):
                # Combine all meshes in scene
                mesh = trimesh.util.concatenate([
                    geom for geom in mesh.geometry.values()
                    if isinstance(geom, trimesh.Trimesh)
                ])

            if not isinstance(mesh, trimesh.Trimesh):
                return {
                    'data': b'',
                    'metadata': {},
                    'success': False,
                    'error': 'Could not load mesh data'
                }

            # Extract vertices (flatten to 1D array)
            vertices = mesh.vertices.flatten().astype('float32')

            # Extract normals
            if mesh.vertex_normals is not None:
                normals = mesh.vertex_normals.flatten().astype('float32')
            else:
                normals = []

            # Extract UVs if available
            if hasattr(mesh.visual, 'uv') and mesh.visual.uv is not None:
                uvs = mesh.visual.uv.flatten().astype('float32')
            else:
                uvs = []

            # Combine all data
            vertex_bytes = vertices.tobytes()
            normal_bytes = normals.tobytes() if len(normals) > 0 else b''
            uv_bytes = uvs.tobytes() if len(uvs) > 0 else b''

            # Combine into single data array
            combined_data = vertex_bytes + normal_bytes + uv_bytes

            metadata = {
                'vertexCount': len(mesh.vertices),
                'triangleCount': len(mesh.faces),
                'hasNormals': len(normals) > 0,
                'hasUVs': len(uvs) > 0,
                'vertexDataSize': len(vertex_bytes),
                'normalDataSize': len(normal_bytes),
                'uvDataSize': len(uv_bytes),
                'totalDataSize': len(combined_data),
                'bounds': {
                    'min': mesh.bounds[0].tolist(),
                    'max': mesh.bounds[1].tolist()
                }
            }

            return {
                'data': combined_data,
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
        """Generate C++ struct for 3D model asset."""
        vertex_count = metadata['vertexCount']
        triangle_count = metadata['triangleCount']
        vertex_data_size = metadata['vertexDataSize']
        normal_data_size = metadata['normalDataSize']
        uv_data_size = metadata['uvDataSize']
        total_size = metadata['totalDataSize']
        has_normals = metadata['hasNormals']
        has_uvs = metadata['hasUVs']

        # Format byte array
        byte_array = self._format_byte_array(data)

        # Build struct
        struct = f"""#include "assets/ModelAsset.h"

struct Asset_{name} : public ModelAsset {{
    Asset_{name}()
        :
            ModelAsset()
    {{
        assetType = ASSET_TYPE_MODEL;
        assetExt = ASSET_EXT_GLB;  // Note: May need manual adjustment
        data = modelData;
        vertexCount = {vertex_count};
        triangleCount = {triangle_count};
        vertexDataSize = {vertex_data_size};
        normalDataSize = {normal_data_size};
        uvDataSize = {uv_data_size};
        totalDataSize = {total_size};
        hasNormals = {"true" if has_normals else "false"};
        hasUVs = {"true" if has_uvs else "false"};
    }}

    const unsigned char* GetData() override {{
        return modelData;
    }}

    // Access vertex data as floats (3 floats per vertex)
    const float* GetVertices() override {{
        return reinterpret_cast<const float*>(modelData);
    }}

    // Access normal data as floats (3 floats per normal)
    const float* GetNormals() override {{
        if (!hasNormals) return nullptr;
        return reinterpret_cast<const float*>(modelData + vertexDataSize);
    }}

    // Access UV data as floats (2 floats per vertex)
    const float* GetUVs() override {{
        if (!hasUVs) return nullptr;
        return reinterpret_cast<const float*>(modelData + vertexDataSize + normalDataSize);
    }}

private:
    static const unsigned char modelData[{total_size}];
}};

const unsigned char Asset_{name}::modelData[{total_size}] = {{
{byte_array}
}};
"""
        return struct
