# Serial Interface Application

A professional serial communication GUI application with automatic session detection and advanced monitoring features.

## Features

- **Automatic Session Detection**: Tracks sessions based on port disconnect/reconnect events
- **Tabbed Interface**: Main terminal + up to 10 session tabs with pin/close capability
- **Regex Capture Panel**: Live data monitoring with customizable regex patterns
- **Settings Auto-Save**: Automatically saves and restores all preferences, regex rules, and window layout
- **Data Logging**: Saves session logs with timestamps
- **Hex/ASCII Display**: Toggle between hex and ASCII display modes
- **Auto-Reconnect**: Automatically reconnects when device becomes available
- **Session History**: View statistics for all sessions

## Installation

```bash
cd Python
pip install pyserial
# or
uv pip install pyserial
```

## Usage

### Starting the Application

```bash
python serial_interface_gui.py
# or
uv run serial_interface_gui.py
```

### Settings Management

All settings are automatically saved to `serial_interface_settings.json` when you close the application:
- Window size and position
- Last used port and baudrate
- Display preferences (timestamps, hex mode, autoscroll)
- All regex capture rules

**Manual Export/Import**:
- File → Export Settings... (save configuration to custom file)
- File → Import Settings... (load configuration from file)

See [SETTINGS_INFO.md](SETTINGS_INFO.md) for detailed settings documentation.

### Regex Capture Rules

Create live monitors for specific data patterns:

1. Click "+ Add Capture Rule"
2. Enter a name (e.g., "Loop Time")
3. Enter regex pattern (e.g., `Loop Time: ([\d.]+) ms`)
4. Use capture groups `()` to extract values

**Example Patterns**:
- `Temperature: ([\d.]+)°C` - Extract temperature value
- `FPS: (\d+)` - Extract frame rate
- `Error: (.+)` - Capture error messages

Rules are automatically saved and restored on next launch.

---

# Asset Conversion System

Smart asset conversion tool that converts media files from `raw_assets/` to C++ header files in `assets/`.

## Features

- **Smart Change Detection**: Only converts files that have changed
- **Plugin-Based Architecture**: Easy to add new file format converters
- **Multiple Format Support**: Images, audio, video, 3D models, sprites
- **Automatic Tracking**: Database tracks conversions and file changes
- **Clean Headers**: Auto-generated C++ headers with metadata

## Installation

### Core Dependencies (Required)

```bash
cd Python
pip install Pillow
```

### Optional Dependencies

Install only what you need:

```bash
# For audio conversion (MP3, OGG)
pip install pydub

# For video processing
pip install opencv-python

# For 3D model conversion
pip install trimesh
```

## Usage

### Basic Usage

1. Place your media files in `raw_assets/` directory
2. Run the conversion script:

```bash
cd Python
python convert_assets.py
```

3. Find converted headers in `assets/` directory

## Supported Formats

- **Images**: `.png`, `.jpg`, `.jpeg`, `.bmp`, `.gif`
- **Audio**: `.wav`, `.mp3`, `.ogg`
- **Video**: `.mp4`, `.avi`, `.mov`
- **3D Models**: `.glb`, `.gltf`, `.obj`
- **Sprites**: `.aseprite`, `.ase`

## Adding New Converters

Create a new file in `converters/` directory inheriting from `BaseConverter`. It will be automatically discovered.

See existing converters for examples.
