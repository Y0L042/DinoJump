#!/usr/bin/env python3
"""
Game of Life Debug Visualizer

This script reads serial output from the GoL Arduino simulation and visualizes it.
It can capture data from serial port and save to file, then visualize the frames.

Usage:
    # Capture from serial port
    python visualize_gol.py --capture --port COM3 --baudrate 115200 --output gol_debug.txt

    # Visualize from file
    python visualize_gol.py --visualize --input gol_debug.txt

    # Do both (capture and visualize)
    python visualize_gol.py --port COM3 --baudrate 115200 --output gol_debug.txt --visualize

Requirements:
    pip install pyserial matplotlib numpy
"""

import argparse
import sys
import time

# Import serial first
try:
    import serial
except ImportError:
    print("Error: pyserial not installed. Run: pip install pyserial")
    sys.exit(1)

# Import numpy
try:
    import numpy as np
except ImportError:
    print("Error: numpy not installed. Run: pip install numpy")
    sys.exit(1)

# Set matplotlib backend before importing pyplot
import matplotlib
matplotlib.use('TkAgg')  # Use TkAgg backend which is more reliable on Windows

try:
    import matplotlib.pyplot as plt
except ImportError:
    print("Error: matplotlib not installed. Run: pip install matplotlib")
    sys.exit(1)


def capture_serial(port, baudrate, output_file, num_frames=None):
    """
    Capture serial data from Arduino and save to file.

    Args:
        port: Serial port (e.g., 'COM3' or '/dev/ttyUSB0')
        baudrate: Baud rate (e.g., 115200)
        output_file: Output file path
        num_frames: Number of frames to capture (None for continuous until Ctrl+C)
    """
    print(f"Opening serial port {port} at {baudrate} baud...")

    try:
        ser = serial.Serial(port, baudrate, timeout=1)
        time.sleep(2)  # Wait for connection to stabilize

        print(f"Capturing to {output_file}...")
        print("Press Ctrl+C to stop")

        frames_captured = 0
        with open(output_file, 'w') as f:
            while True:
                if num_frames and frames_captured >= num_frames:
                    break

                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    f.write(line + '\n')
                    f.flush()

                    if line == "FRAME_END":
                        frames_captured += 1
                        print(f"Captured frame {frames_captured}", end='\r')

    except KeyboardInterrupt:
        print(f"\nCapture stopped. Captured {frames_captured} frames.")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        if 'ser' in locals():
            ser.close()
            print("Serial port closed.")


def parse_frames(input_file):
    """
    Parse frames from the captured file.

    Args:
        input_file: Path to file containing captured serial data

    Returns:
        List of (width, height, frame_data) tuples
    """
    frames = []
    current_frame = None
    width, height = None, None

    print(f"Parsing frames from {input_file}...")

    with open(input_file, 'r') as f:
        for line in f:
            line = line.strip()

            if line == "FRAME_START":
                current_frame = []
                width, height = None, None
            elif line == "FRAME_END":
                if current_frame is not None and width and height:
                    frame_array = np.array(current_frame, dtype=np.uint8)
                    frames.append((width, height, frame_array))
                current_frame = None
            elif current_frame is not None:
                if width is None:
                    # First line after FRAME_START contains dimensions
                    parts = line.split()
                    if len(parts) == 2:
                        width, height = int(parts[0]), int(parts[1])
                else:
                    # Parse row data
                    row = [int(x) for x in line.split(',')]
                    current_frame.extend(row)

    print(f"Parsed {len(frames)} frames")
    return frames


def visualize_frames(frames):
    """
    Visualize frames interactively using matplotlib.

    Args:
        frames: List of (width, height, frame_data) tuples
    """
    if not frames:
        print("No frames to visualize!")
        return

    fig, ax = plt.subplots(figsize=(10, 12))
    current_frame_idx = [0]  # Use list to allow modification in nested function

    def update_display():
        width, height, data = frames[current_frame_idx[0]]

        # Reshape data to 2D array
        grid = data.reshape((height, width))

        # Count live cells
        live_cells = np.sum(grid)

        ax.clear()
        ax.imshow(grid, cmap='binary', interpolation='nearest')
        ax.set_title(f'Frame {current_frame_idx[0] + 1}/{len(frames)} | Live cells: {live_cells}')
        ax.set_xlabel(f'Width: {width}')
        ax.set_ylabel(f'Height: {height}')
        ax.grid(True, alpha=0.3)

        fig.canvas.draw()

    def on_key(event):
        if event.key == 'right' or event.key == ' ':
            current_frame_idx[0] = min(current_frame_idx[0] + 1, len(frames) - 1)
            update_display()
        elif event.key == 'left':
            current_frame_idx[0] = max(current_frame_idx[0] - 1, 0)
            update_display()
        elif event.key == 'home':
            current_frame_idx[0] = 0
            update_display()
        elif event.key == 'end':
            current_frame_idx[0] = len(frames) - 1
            update_display()
        elif event.key == 'q' or event.key == 'escape':
            plt.close()

    fig.canvas.mpl_connect('key_press_event', on_key)

    print("\nControls:")
    print("  Right Arrow / Space: Next frame")
    print("  Left Arrow: Previous frame")
    print("  Home: First frame")
    print("  End: Last frame")
    print("  Q / Escape: Quit")

    update_display()
    plt.show()


def main():
    parser = argparse.ArgumentParser(
        description='Game of Life Serial Debug Visualizer',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument('--capture', action='store_true',
                        help='Capture data from serial port')
    parser.add_argument('--port', type=str, default='COM3',
                        help='Serial port (default: COM3)')
    parser.add_argument('--baudrate', type=int, default=115200,
                        help='Baud rate (default: 115200)')
    parser.add_argument('--output', type=str, default='gol_debug.txt',
                        help='Output file for captured data (default: gol_debug.txt)')
    parser.add_argument('--frames', type=int,
                        help='Number of frames to capture (default: continuous)')

    parser.add_argument('--visualize', action='store_true',
                        help='Visualize frames from file')
    parser.add_argument('--input', type=str, default='gol_debug.txt',
                        help='Input file to visualize (default: gol_debug.txt)')

    args = parser.parse_args()

    # If no mode specified, default to capture and visualize
    if not args.capture and not args.visualize:
        args.capture = True
        args.visualize = True

    # Capture phase
    if args.capture:
        capture_serial(args.port, args.baudrate, args.output, args.frames)

    # Visualize phase
    if args.visualize:
        frames = parse_frames(args.input)
        visualize_frames(frames)


if __name__ == '__main__':
    main()
