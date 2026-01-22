"""
Serial Interface Application with Session Detection

This application connects to a serial port and monitors communication.
Sessions are detected based on port disconnect/reconnect events.
Each session is tracked separately with timestamps and data logs.
"""

import serial
import serial.tools.list_ports
import time
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable
import queue


class SerialSession:
    """Represents a single serial communication session."""
    
    def __init__(self, session_id: int, port: str, baudrate: int):
        self.session_id = session_id
        self.port = port
        self.baudrate = baudrate
        self.start_time = datetime.now()
        self.end_time: Optional[datetime] = None
        self.bytes_received = 0
        self.bytes_sent = 0
        self.lines_received = 0
        self.data_log = []
        
    def add_received_data(self, data: bytes):
        """Add received data to the session log."""
        self.bytes_received += len(data)
        self.data_log.append({
            'timestamp': datetime.now(),
            'direction': 'RX',
            'data': data
        })
        
    def add_sent_data(self, data: bytes):
        """Add sent data to the session log."""
        self.bytes_sent += len(data)
        self.data_log.append({
            'timestamp': datetime.now(),
            'direction': 'TX',
            'data': data
        })
        
    def end_session(self):
        """Mark the session as ended."""
        self.end_time = datetime.now()
        
    def get_duration(self) -> float:
        """Get session duration in seconds."""
        end = self.end_time if self.end_time else datetime.now()
        return (end - self.start_time).total_seconds()
    
    def save_to_file(self, directory: Path):
        """Save session data to a log file."""
        directory.mkdir(parents=True, exist_ok=True)
        filename = f"session_{self.session_id}_{self.start_time.strftime('%Y%m%d_%H%M%S')}.log"
        filepath = directory / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"=== Serial Session {self.session_id} ===\n")
            f.write(f"Port: {self.port}\n")
            f.write(f"Baudrate: {self.baudrate}\n")
            f.write(f"Start: {self.start_time}\n")
            f.write(f"End: {self.end_time}\n")
            f.write(f"Duration: {self.get_duration():.2f} seconds\n")
            f.write(f"Bytes RX: {self.bytes_received}\n")
            f.write(f"Bytes TX: {self.bytes_sent}\n")
            f.write("\n=== Data Log ===\n")
            
            for entry in self.data_log:
                timestamp = entry['timestamp'].strftime('%H:%M:%S.%f')[:-3]
                direction = entry['direction']
                data = entry['data']
                
                # Try to decode as UTF-8, fallback to hex
                try:
                    data_str = data.decode('utf-8', errors='replace').strip()
                    f.write(f"[{timestamp}] {direction}: {data_str}\n")
                except Exception:
                    data_hex = data.hex()
                    f.write(f"[{timestamp}] {direction}: {data_hex}\n")
        
        print(f"Session {self.session_id} saved to {filepath}")


class SerialInterface:
    """
    Serial interface with automatic session detection.
    
    Sessions are created when the port opens and ended when it closes.
    """
    
    def __init__(self, 
                 port: Optional[str] = None,
                 baudrate: int = 115200,
                 auto_reconnect: bool = True,
                 log_directory: str = "serial_logs"):
        """
        Initialize the serial interface.
        
        Args:
            port: Serial port name (e.g., 'COM3' or '/dev/ttyUSB0'). If None, will auto-detect.
            baudrate: Communication speed (default: 115200)
            auto_reconnect: Automatically reconnect when port becomes available
            log_directory: Directory to save session logs
        """
        self.port = port
        self.baudrate = baudrate
        self.auto_reconnect = auto_reconnect
        self.log_directory = Path(log_directory)
        
        self.serial_port: Optional[serial.Serial] = None
        self.current_session: Optional[SerialSession] = None
        self.session_counter = 0
        self.sessions = []
        
        self.running = False
        self.read_thread: Optional[threading.Thread] = None
        self.monitor_thread: Optional[threading.Thread] = None
        
        self.receive_queue = queue.Queue()
        self.data_callbacks = []
        self.session_callbacks = []
        
    def add_data_callback(self, callback: Callable[[bytes], None]):
        """Add a callback function to be called when data is received."""
        self.data_callbacks.append(callback)
        
    def add_session_callback(self, callback: Callable[[SerialSession, str], None]):
        """
        Add a callback for session events.
        
        Args:
            callback: Function that takes (session, event_type) where event_type 
                     is 'start' or 'end'
        """
        self.session_callbacks.append(callback)
        
    def list_available_ports(self):
        """List all available serial ports."""
        ports = serial.tools.list_ports.comports()
        print("\nAvailable Serial Ports:")
        if not ports:
            print("  No ports found")
        for port in ports:
            print(f"  {port.device}: {port.description}")
        return [port.device for port in ports]
        
    def connect(self, port: Optional[str] = None) -> bool:
        """
        Connect to the serial port and start a new session.
        
        Args:
            port: Serial port to connect to. If None, uses the configured port.
            
        Returns:
            True if connection successful, False otherwise
        """
        if port:
            self.port = port
            
        if not self.port:
            # Auto-detect first available port
            available = self.list_available_ports()
            if available:
                self.port = available[0]
                print(f"Auto-selected port: {self.port}")
            else:
                print("No serial ports available")
                return False
        
        # Verify port exists before attempting connection
        available_ports = [p.device for p in serial.tools.list_ports.comports()]
        if self.port not in available_ports:
            raise ValueError(f"Port {self.port} not found. Available ports: {available_ports}")
        
        try:
            self.serial_port = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=0.5,  # Shorter timeout for more responsive operation
                write_timeout=0.5  # Prevent write operations from blocking
            )
            
            # Start new session
            self.session_counter += 1
            self.current_session = SerialSession(
                self.session_counter,
                self.port,
                self.baudrate
            )
            self.sessions.append(self.current_session)
            
            print(f"\n{'='*50}")
            print(f"Session {self.session_counter} Started")
            print(f"Port: {self.port}")
            print(f"Baudrate: {self.baudrate}")
            print(f"Time: {self.current_session.start_time}")
            print(f"{'='*50}\n")
            
            # Notify callbacks
            for callback in self.session_callbacks:
                try:
                    callback(self.current_session, 'start')
                except Exception as e:
                    print(f"Error in session callback: {e}")
            
            return True
            
        except serial.SerialException as e:
            print(f"Failed to connect to {self.port}: {e}")
            self.serial_port = None
            return False
            
    def disconnect(self, save_session: bool = True):
        """
        Disconnect from the serial port and end the current session.
        
        Args:
            save_session: Whether to save the session log to file
        """
        if self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.close()
            except Exception:
                pass
                
        if self.current_session:
            self.current_session.end_session()
            
            print(f"\n{'='*50}")
            print(f"Session {self.current_session.session_id} Ended")
            print(f"Duration: {self.current_session.get_duration():.2f} seconds")
            print(f"Bytes RX: {self.current_session.bytes_received}")
            print(f"Bytes TX: {self.current_session.bytes_sent}")
            print(f"{'='*50}\n")
            
            # Notify callbacks
            for callback in self.session_callbacks:
                try:
                    callback(self.current_session, 'end')
                except Exception as e:
                    print(f"Error in session callback: {e}")
            
            if save_session:
                self.current_session.save_to_file(self.log_directory)
                
            self.current_session = None
            
        self.serial_port = None
        
    def send(self, data: str) -> bool:
        """
        Send data through the serial port.
        
        Args:
            data: String data to send
            
        Returns:
            True if sent successfully, False otherwise
        """
        if not self.serial_port or not self.serial_port.is_open:
            print("Cannot send: Port not open")
            return False
            
        try:
            data_bytes = data.encode('utf-8')
            self.serial_port.write(data_bytes)
            
            if self.current_session:
                self.current_session.add_sent_data(data_bytes)
                
            return True
        except Exception as e:
            print(f"Error sending data: {e}")
            return False
            
    def _read_loop(self):
        """Background thread for reading serial data."""
        while self.running:
            try:
                if self.serial_port and self.serial_port.is_open:
                    if self.serial_port.in_waiting:
                        data = self.serial_port.read(self.serial_port.in_waiting)
                        
                        if data and self.current_session:
                            self.current_session.add_received_data(data)
                            
                            # Put data in queue for processing
                            self.receive_queue.put(data)
                            
                            # Call callbacks
                            for callback in self.data_callbacks:
                                try:
                                    callback(data)
                                except Exception as e:
                                    print(f"Error in data callback: {e}")
                else:
                    time.sleep(0.1)
                    
            except serial.SerialException:
                # Port disconnected
                print("Port disconnected!")
                self.disconnect()
                # Don't break - let the loop continue so auto-reconnect can work
                time.sleep(0.5)  # Brief pause before checking again
            except Exception as e:
                print(f"Error in read loop: {e}")
                time.sleep(0.1)
                
    def _monitor_loop(self):
        """Background thread for monitoring port status and auto-reconnecting."""
        reconnect_delay = 2.0  # seconds
        
        while self.running:
            # Check if we should reconnect
            if self.auto_reconnect and not (self.serial_port and self.serial_port.is_open):
                try:
                    available_ports = [p.device for p in serial.tools.list_ports.comports()]
                    if self.port in available_ports:
                        print(f"Port {self.port} available, reconnecting...")
                        if self.connect():
                            print("Reconnected successfully")
                except Exception as e:
                    print(f"Reconnect attempt failed: {e}")
                    
            time.sleep(reconnect_delay)
            
    def start(self):
        """Start the serial interface (connect and begin monitoring)."""
        if self.running:
            print("Interface already running")
            return
            
        self.running = True
        
        # Try to connect
        self.connect()
        
        # Start background threads
        self.read_thread = threading.Thread(target=self._read_loop, daemon=True)
        self.read_thread.start()
        
        if self.auto_reconnect:
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            
    def stop(self):
        """Stop the serial interface and save current session."""
        self.running = False
        
        # Wait for threads to finish
        if self.read_thread:
            self.read_thread.join(timeout=2.0)
        if self.monitor_thread:
            self.monitor_thread.join(timeout=2.0)
            
        self.disconnect()
        
        print(f"\nTotal sessions: {len(self.sessions)}")
        
    def get_received_data(self, timeout: float = 0.1) -> Optional[bytes]:
        """
        Get received data from the queue (non-blocking).
        
        Args:
            timeout: How long to wait for data (seconds)
            
        Returns:
            Received data bytes or None if no data available
        """
        try:
            return self.receive_queue.get(timeout=timeout)
        except queue.Empty:
            return None


def example_usage():
    """Example of how to use the SerialInterface class."""
    
    # Create interface
    interface = SerialInterface(
        port=None,  # Auto-detect
        baudrate=115200,
        auto_reconnect=True,
        log_directory="serial_logs"
    )
    
    # Add a callback to print received data
    def print_data(data: bytes):
        try:
            text = data.decode('utf-8', errors='replace')
            print(f"RX: {text.strip()}")
        except Exception:
            print(f"RX (hex): {data.hex()}")
    
    interface.add_data_callback(print_data)
    
    # Add a callback for session events
    def session_event(session: SerialSession, event_type: str):
        if event_type == 'start':
            print(f"[SESSION] New session {session.session_id} started")
        elif event_type == 'end':
            print(f"[SESSION] Session {session.session_id} ended after {session.get_duration():.1f}s")
    
    interface.add_session_callback(session_event)
    
    # Start the interface
    interface.start()
    
    # Main loop - send commands and handle data
    try:
        print("\nSerial Interface Running")
        print("Type 'quit' to exit, 'ports' to list ports, or any text to send")
        print("-" * 50)
        
        while True:
            user_input = input("> ")
            
            if user_input.lower() == 'quit':
                break
            elif user_input.lower() == 'ports':
                interface.list_available_ports()
            elif user_input:
                interface.send(user_input + '\n')
                
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    finally:
        interface.stop()


if __name__ == "__main__":
    example_usage()
