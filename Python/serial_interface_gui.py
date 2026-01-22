"""
Serial Interface GUI Application with Session Detection

A graphical interface for monitoring serial communication with automatic session detection.
Sessions are tracked when the port disconnects and reconnects.
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
from datetime import datetime
from typing import Optional, Dict, List
import queue
import re
import threading
import json
from pathlib import Path

from serial_interface import SerialInterface, SerialSession


class SessionTab:
    """Represents a tab for a single session."""
    
    def __init__(self, parent: ttk.Notebook, session: SerialSession, is_pinned: bool = False):
        self.session = session
        self.is_pinned = is_pinned
        self.frame = ttk.Frame(parent)
        self.max_buffer_lines = 5000  # Limit buffer for performance
        
        # Create data display for this session
        self.data_display = scrolledtext.ScrolledText(
            self.frame,
            width=100,
            height=25,
            font=("Consolas", 9),
            wrap=tk.WORD,
            state='disabled',
            undo=False,  # Disable undo for better performance
            maxundo=0
        )
        self.data_display.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Configure text tags
        self.data_display.tag_config("rx", foreground="#00AA00")
        self.data_display.tag_config("tx", foreground="#0066FF")
        self.data_display.tag_config("session", foreground="#FF6600", font=("Consolas", 9, "bold"))
        self.data_display.tag_config("timestamp", foreground="#888888")
        self.data_display.tag_config("error", foreground="#FF0000")
        
        # Session info panel
        info_frame = ttk.Frame(self.frame)
        info_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(info_frame, text=f"Session {session.session_id}").pack(side=tk.LEFT, padx=5)
        ttk.Label(info_frame, text=f"Port: {session.port}").pack(side=tk.LEFT, padx=5)
        ttk.Label(info_frame, text=f"Baudrate: {session.baudrate}").pack(side=tk.LEFT, padx=5)
        
        self.duration_label = ttk.Label(info_frame, text="Duration: 0:00:00")
        self.duration_label.pack(side=tk.LEFT, padx=15)
        
        self.rx_label = ttk.Label(info_frame, text="RX: 0 bytes")
        self.rx_label.pack(side=tk.LEFT, padx=5)
        
        self.tx_label = ttk.Label(info_frame, text="TX: 0 bytes")
        self.tx_label.pack(side=tk.LEFT, padx=5)
        
        # Pin indicator
        self.pin_label = ttk.Label(info_frame, text="📌 PINNED" if is_pinned else "")
        self.pin_label.pack(side=tk.RIGHT, padx=5)
        
    def append_text(self, text: str, tag: Optional[str] = None):
        """Append text to this tab's display (without scrolling - handled by GUI update, with buffer limit)."""
        try:
            self.data_display.configure(state='normal')
            if tag:
                self.data_display.insert(tk.END, text, tag)
            else:
                self.data_display.insert(tk.END, text)
            
            # Limit buffer size for performance
            line_count = int(self.data_display.index('end-1c').split('.')[0])
            if line_count > self.max_buffer_lines:
                lines_to_delete = line_count - self.max_buffer_lines
                self.data_display.delete('1.0', f'{lines_to_delete}.0')
            
            # Note: Scrolling is now handled in _update_gui to reduce scroll operations
            self.data_display.configure(state='disabled')
        except tk.TclError:
            pass  # Widget might have been destroyed
        
    def update_stats(self):
        """Update session statistics display."""
        duration = self.session.get_duration()
        hours = int(duration // 3600)
        minutes = int((duration % 3600) // 60)
        seconds = int(duration % 60)
        self.duration_label.configure(text=f"Duration: {hours}:{minutes:02d}:{seconds:02d}")
        self.rx_label.configure(text=f"RX: {self.session.bytes_received} bytes")
        self.tx_label.configure(text=f"TX: {self.session.bytes_sent} bytes")
        
    def toggle_pin(self):
        """Toggle pin status."""
        self.is_pinned = not self.is_pinned
        self.pin_label.configure(text="📌 PINNED" if self.is_pinned else "")
        return self.is_pinned


class SerialInterfaceGUI:
    """GUI application for serial communication with session tracking."""
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Serial Interface - Session Monitor")
        self.root.geometry("1000x700")
        
        # Settings file
        self.settings_file = Path("serial_interface_settings.json")
        
        # Serial interface
        self.interface: Optional[SerialInterface] = None
        self.is_running = False
        
        # GUI update queue
        self.gui_queue = queue.Queue()
        
        # Session tab management
        self.session_tabs: Dict[int, SessionTab] = {}  # session_id -> SessionTab
        self.max_sessions = 10
        
        # Regex capture rules and optimization
        self.capture_rules: List[Dict] = []  # List of {name, pattern, compiled_regex, value_label, last_value}
        self.capture_buffer = ""  # Buffer for accumulating text before regex processing
        self.capture_buffer_max = 10000  # Max buffer size before forced processing
        self.capture_counter = 0  # Counter for batching
        self.capture_batch_size = 10  # Process regex every N packets
        
        # Line buffering for proper display formatting
        self.line_buffer = ""  # Accumulates data until newline
        self.last_timestamp = None  # Track when line started
        
        # Performance optimization: batch display updates
        self.display_batch = []  # Batch text insertions
        self.max_display_buffer_lines = 5000  # Max lines to keep in display
        self.display_update_pending = False
        
        # Setup GUI
        self._create_widgets()
        self._create_menu()
        self._layout_widgets()
        
        # Load saved settings
        self._load_settings()
        
        # Start GUI update loop
        self._update_gui()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
        
    def _create_menu(self):
        """Create menu bar."""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Save Current Tab Log", command=self._save_log)
        file_menu.add_command(label="Clear Current Tab", command=self._clear_log)
        file_menu.add_separator()
        file_menu.add_command(label="Export Settings...", command=self._export_settings)
        file_menu.add_command(label="Import Settings...", command=self._import_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_closing)
        
        # Session menu
        session_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Session", menu=session_menu)
        session_menu.add_command(label="Pin Current Tab", command=self._pin_current_tab)
        session_menu.add_command(label="Close Current Tab", command=self._close_current_tab)
        session_menu.add_command(label="Close All Unpinned Tabs", command=self._close_unpinned_tabs)
        session_menu.add_separator()
        session_menu.add_command(label="Session History", command=self._show_session_history)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About", command=self._show_about)
        
    def _create_widgets(self):
        """Create all GUI widgets."""
        
        # ===== Connection Frame =====
        self.conn_frame = ttk.LabelFrame(self.root, text="Connection", padding=10)
        
        # Port selection
        ttk.Label(self.conn_frame, text="Port:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(self.conn_frame, textvariable=self.port_var, width=20)
        self.port_combo.grid(row=0, column=1, padx=5)
        
        self.refresh_btn = ttk.Button(self.conn_frame, text="Refresh", command=self._refresh_ports)
        self.refresh_btn.grid(row=0, column=2, padx=5)
        
        # Baudrate
        ttk.Label(self.conn_frame, text="Baudrate:").grid(row=0, column=3, sticky=tk.W, padx=5)
        self.baudrate_var = tk.StringVar(value="115200")
        self.baudrate_combo = ttk.Combobox(
            self.conn_frame, 
            textvariable=self.baudrate_var,
            values=["9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"],
            width=10
        )
        self.baudrate_combo.grid(row=0, column=4, padx=5)
        
        # Auto-reconnect checkbox
        self.auto_reconnect_var = tk.BooleanVar(value=True)
        self.auto_reconnect_check = ttk.Checkbutton(
            self.conn_frame,
            text="Auto-reconnect",
            variable=self.auto_reconnect_var
        )
        self.auto_reconnect_check.grid(row=0, column=5, padx=10)
        
        # Connect/Disconnect button
        self.connect_btn = ttk.Button(
            self.conn_frame,
            text="Connect",
            command=self._toggle_connection,
            style="Accent.TButton"
        )
        self.connect_btn.grid(row=0, column=6, padx=5)
        
        # ===== Status Frame =====
        self.status_frame = ttk.LabelFrame(self.root, text="Status", padding=10)
        
        # Current session info
        ttk.Label(self.status_frame, text="Session:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.session_label = ttk.Label(self.status_frame, text="No active session", foreground="gray")
        self.session_label.grid(row=0, column=1, sticky=tk.W, padx=5)
        
        ttk.Label(self.status_frame, text="Duration:").grid(row=0, column=2, sticky=tk.W, padx=15)
        self.duration_label = ttk.Label(self.status_frame, text="0:00:00")
        self.duration_label.grid(row=0, column=3, sticky=tk.W, padx=5)
        
        ttk.Label(self.status_frame, text="RX:").grid(row=0, column=4, sticky=tk.W, padx=15)
        self.rx_label = ttk.Label(self.status_frame, text="0 bytes")
        self.rx_label.grid(row=0, column=5, sticky=tk.W, padx=5)
        
        ttk.Label(self.status_frame, text="TX:").grid(row=0, column=6, sticky=tk.W, padx=15)
        self.tx_label = ttk.Label(self.status_frame, text="0 bytes")
        self.tx_label.grid(row=0, column=7, sticky=tk.W, padx=5)
        
        # ===== Main Content Frame (Data Monitor + Capture Panel) =====
        self.content_frame = ttk.Frame(self.root)
        
        # ===== Tabbed Data Display Frame (Left side) =====
        self.data_frame = ttk.LabelFrame(self.content_frame, text="Data Monitor", padding=10)
        self.data_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Create notebook (tabbed interface)
        self.notebook = ttk.Notebook(self.data_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # Create main terminal tab
        self.main_tab_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.main_tab_frame, text="Main Terminal")
        
        # Main terminal data display
        self.data_display = scrolledtext.ScrolledText(
            self.main_tab_frame,
            width=100,
            height=25,
            font=("Consolas", 9),
            wrap=tk.WORD,
            state='disabled',
            undo=False,  # Disable undo for better performance
            maxundo=0
        )
        self.data_display.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Configure text tags for coloring
        self.data_display.tag_config("rx", foreground="#00AA00")
        self.data_display.tag_config("tx", foreground="#0066FF")
        self.data_display.tag_config("session", foreground="#FF6600", font=("Consolas", 9, "bold"))
        self.data_display.tag_config("timestamp", foreground="#888888")
        self.data_display.tag_config("error", foreground="#FF0000")
        
        # Add right-click menu to tabs
        self.notebook.bind("<Button-3>", self._show_tab_context_menu)
        
        # ===== Regex Capture Panel (Right side) =====
        self.capture_frame = ttk.LabelFrame(self.content_frame, text="Regex Capture", padding=10)
        self.capture_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(10, 0))
        
        # Set minimum width for capture panel
        self.capture_frame.config(width=300)
        
        # Capture rules list frame
        capture_list_frame = ttk.Frame(self.capture_frame)
        capture_list_frame.pack(fill=tk.BOTH, expand=True)
        
        # Pause toggle for regex capture
        pause_frame = ttk.Frame(self.capture_frame)
        pause_frame.pack(fill=tk.X, pady=(0, 5))
        
        self.capture_paused_var = tk.BooleanVar(value=False)
        pause_check = ttk.Checkbutton(
            pause_frame,
            text="⏸ Pause Regex Capture",
            variable=self.capture_paused_var,
            command=self._toggle_capture_pause
        )
        pause_check.pack(anchor=tk.W)
        
        # Scrollable frame for capture rules
        capture_canvas = tk.Canvas(capture_list_frame, width=280, highlightthickness=0)
        capture_scrollbar = ttk.Scrollbar(capture_list_frame, orient="vertical", command=capture_canvas.yview)
        self.capture_rules_frame = ttk.Frame(capture_canvas)
        
        self.capture_rules_frame.bind(
            "<Configure>",
            lambda e: capture_canvas.configure(scrollregion=capture_canvas.bbox("all"))
        )
        
        capture_canvas.create_window((0, 0), window=self.capture_rules_frame, anchor="nw")
        capture_canvas.configure(yscrollcommand=capture_scrollbar.set)
        
        capture_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        capture_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Add rule button
        add_rule_frame = ttk.Frame(self.capture_frame)
        add_rule_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(add_rule_frame, text="+ Add Capture Rule", command=self._add_capture_rule).pack(fill=tk.X)
        
        # ===== Input Frame =====
        self.input_frame = ttk.Frame(self.root, padding=5)
        
        # Send input
        ttk.Label(self.input_frame, text="Send:").pack(side=tk.LEFT, padx=5)
        
        self.send_entry = ttk.Entry(self.input_frame, width=70)
        self.send_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.send_entry.bind("<Return>", lambda e: self._send_data())
        
        # Line ending options
        self.line_ending_var = tk.StringVar(value="\\n")
        line_ending_combo = ttk.Combobox(
            self.input_frame,
            textvariable=self.line_ending_var,
            values=["None", "\\n", "\\r", "\\r\\n"],
            width=8
        )
        line_ending_combo.pack(side=tk.LEFT, padx=5)
        
        self.send_btn = ttk.Button(self.input_frame, text="Send", command=self._send_data)
        self.send_btn.pack(side=tk.LEFT, padx=5)
        self.send_btn.state(['disabled'])
        
        # Hex mode checkbox
        self.hex_display_var = tk.BooleanVar(value=False)
        hex_check = ttk.Checkbutton(
            self.input_frame,
            text="Hex Display",
            variable=self.hex_display_var
        )
        hex_check.pack(side=tk.LEFT, padx=10)
        
        # Timestamp checkbox
        self.timestamp_var = tk.BooleanVar(value=True)
        timestamp_check = ttk.Checkbutton(
            self.input_frame,
            text="Timestamps",
            variable=self.timestamp_var
        )
        timestamp_check.pack(side=tk.LEFT, padx=5)
        
        # Autoscroll checkbox
        self.autoscroll_var = tk.BooleanVar(value=True)
        autoscroll_check = ttk.Checkbutton(
            self.input_frame,
            text="Auto-scroll",
            variable=self.autoscroll_var
        )
        autoscroll_check.pack(side=tk.LEFT, padx=5)
        
    def _layout_widgets(self):
        """Layout all widgets in the main window."""
        self.conn_frame.pack(fill=tk.X, padx=10, pady=5)
        self.status_frame.pack(fill=tk.X, padx=10, pady=5)
        self.content_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        self.input_frame.pack(fill=tk.X, padx=10, pady=5)
        
    def _refresh_ports(self):
        """Refresh the list of available serial ports."""
        try:
            import serial.tools.list_ports
            ports = [port.device for port in serial.tools.list_ports.comports()]
            self.port_combo['values'] = ports
            if ports:
                if not self.port_var.get() or self.port_var.get() not in ports:
                    self.port_combo.current(0)
                self._append_to_display(f"Found {len(ports)} port(s)\n", "session")
            else:
                self._append_to_display("No serial ports found\n", "error")
        except Exception as e:
            self._append_to_display(f"Error refreshing ports: {e}\n", "error")
            messagebox.showerror("Error", f"Failed to list serial ports:\n{str(e)}")
            
    def _toggle_connection(self):
        """Toggle connection state (connect/disconnect)."""
        if not self.is_running:
            self._connect()
        else:
            self._disconnect()
            
    def _connect(self):
        """Connect to the serial port."""
        port = self.port_var.get()
        if not port:
            messagebox.showwarning("No Port", "Please select a serial port")
            return
            
        try:
            baudrate = int(self.baudrate_var.get())
        except ValueError:
            messagebox.showerror("Invalid Baudrate", "Please enter a valid baudrate")
            return
        
        # Disable connect button temporarily
        self.connect_btn.state(['disabled'])
        self.connect_btn.configure(text="Connecting...")
        
        # Run connection in background thread to avoid freezing GUI
        def connect_thread():
            try:
                print(f"[DEBUG] Starting connection thread for {port} at {baudrate}")
                
                # Create interface
                print(f"[DEBUG] Creating SerialInterface object...")
                self.interface = SerialInterface(
                    port=port,
                    baudrate=baudrate,
                    auto_reconnect=self.auto_reconnect_var.get(),
                    log_directory="serial_logs"
                )
                
                # Add callbacks
                print(f"[DEBUG] Adding callbacks...")
                self.interface.add_data_callback(self._on_data_received)
                self.interface.add_session_callback(self._on_session_event)
                
                # Start interface
                print(f"[DEBUG] Calling interface.start()...")
                self.interface.start()
                
                print(f"[DEBUG] Connection successful!")
                # Update UI on success (must be done in main thread)
                self.root.after(0, self._connect_success)
                
            except Exception as e:
                # Connection failed - update UI (must be done in main thread)
                print(f"[DEBUG] Connection failed: {e}")
                import traceback
                traceback.print_exc()
                error_msg = str(e)
                self.root.after(0, lambda: self._connect_failed(port, error_msg))
        
        # Start connection thread
        thread = threading.Thread(target=connect_thread, daemon=True)
        thread.start()
        
    def _connect_success(self):
        """Called when connection succeeds (runs in main thread)."""
        self.is_running = True
        self.connect_btn.configure(text="Disconnect")
        self.connect_btn.state(['!disabled'])
        self.send_btn.state(['!disabled'])
        self.port_combo.state(['disabled'])
        self.baudrate_combo.state(['disabled'])
        self._append_to_display("Connected successfully\n", "session")
        
    def _connect_failed(self, port: str, error_msg: str):
        """Called when connection fails (runs in main thread)."""
        self.connect_btn.configure(text="Connect")
        self.connect_btn.state(['!disabled'])
        self._append_to_display(f"Connection failed: {error_msg}\n", "error")
        messagebox.showerror("Connection Error", f"Failed to connect to {port}:\n{error_msg}")
        if self.interface:
            try:
                self.interface.stop()
            except Exception:
                pass
            self.interface = None
        
    def _disconnect(self):
        """Disconnect from the serial port."""
        if self.interface:
            try:
                self.interface.stop()
            except Exception as e:
                self._append_to_display(f"Error during disconnect: {e}\n", "error")
            finally:
                self.interface = None
        
        # Clear all buffers to avoid stale data
        self.capture_buffer = ""
        self.capture_counter = 0
        self.line_buffer = ""
        self.last_timestamp = None
            
        # Update UI
        self.is_running = False
        self.connect_btn.configure(text="Connect")
        self.connect_btn.state(['!disabled'])
        self.send_btn.state(['disabled'])
        self.port_combo.state(['!disabled'])
        self.baudrate_combo.state(['!disabled'])
        
    def _send_data(self):
        """Send data through the serial port."""
        if not self.interface:
            return
            
        data = self.send_entry.get()
        if not data:
            return
            
        # Add line ending
        line_ending = self.line_ending_var.get()
        if line_ending != "None":
            line_ending = line_ending.replace("\\n", "\n").replace("\\r", "\r")
            data += line_ending
            
        # Send data
        if self.interface.send(data):
            # Display sent data using the same formatting as received data
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            display_data = data.strip() + '\n'
            self._display_line(display_data, timestamp, is_rx=False)
            
            # Clear entry
            self.send_entry.delete(0, tk.END)
        else:
            self._append_to_display("Failed to send data\n", "error")
            
    def _on_data_received(self, data: bytes):
        """Callback for received data (runs in background thread)."""
        # Queue data for GUI thread
        self.gui_queue.put(('data', data))
        
    def _on_session_event(self, session: SerialSession, event_type: str):
        """Callback for session events (runs in background thread)."""
        # Queue event for GUI thread
        self.gui_queue.put(('session', session, event_type))
        
    def _create_session_tab(self, session: SerialSession):
        """Create a new tab for a session."""
        # Check if we're at max capacity
        if len(self.session_tabs) >= self.max_sessions:
            # Remove oldest unpinned tab
            self._remove_oldest_unpinned_tab()
        
        # Create tab
        tab = SessionTab(self.notebook, session, is_pinned=False)
        self.session_tabs[session.session_id] = tab
        
        # Add to notebook with close button in title
        tab_title = f"Session {session.session_id}"
        self.notebook.add(tab.frame, text=tab_title)
        
        # Write initial session info to the tab
        msg = f"{'='*80}\n"
        msg += f"SESSION {session.session_id} STARTED\n"
        msg += f"Port: {session.port} | Baudrate: {session.baudrate}\n"
        msg += f"Time: {session.start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        msg += f"{'='*80}\n\n"
        tab.append_text(msg, "session")
        
        # Switch to the new tab
        self.notebook.select(tab.frame)
        
    def _remove_oldest_unpinned_tab(self):
        """Remove the oldest unpinned tab to make room."""
        unpinned_tabs = [(sid, tab) for sid, tab in self.session_tabs.items() if not tab.is_pinned]
        
        if unpinned_tabs:
            # Sort by session ID (oldest first)
            unpinned_tabs.sort(key=lambda x: x[0])
            oldest_sid, oldest_tab = unpinned_tabs[0]
            
            # Remove the tab
            self.notebook.forget(oldest_tab.frame)
            del self.session_tabs[oldest_sid]
            
    def _show_tab_context_menu(self, event):
        """Show context menu for tab right-click."""
        try:
            # Get the tab index at the click position
            clicked_tab = self.notebook.index(f"@{event.x},{event.y}")
            
            # Don't show menu for main tab (index 0)
            if clicked_tab == 0:
                return
                
            # Select the clicked tab
            self.notebook.select(clicked_tab)
            
            # Create context menu
            menu = tk.Menu(self.root, tearoff=0)
            menu.add_command(label="Pin Tab", command=self._pin_current_tab)
            menu.add_command(label="Close Tab", command=self._close_current_tab)
            menu.add_separator()
            menu.add_command(label="Save Log", command=self._save_log)
            menu.add_command(label="Clear Display", command=self._clear_log)
            
            menu.post(event.x_root, event.y_root)
        except Exception:
            pass
            
    def _pin_current_tab(self):
        """Pin the current tab."""
        current_index = self.notebook.index(self.notebook.select())
        
        # Don't allow pinning main tab
        if current_index == 0:
            messagebox.showinfo("Info", "The Main Terminal tab cannot be pinned")
            return
            
        # Find the session tab
        current_frame = self.notebook.select()
        for sid, tab in self.session_tabs.items():
            if str(tab.frame) == str(current_frame):
                was_pinned = tab.toggle_pin()
                status = "pinned" if was_pinned else "unpinned"
                messagebox.showinfo("Success", f"Session {sid} tab {status}")
                return
                
    def _close_current_tab(self):
        """Close the current tab."""
        current_index = self.notebook.index(self.notebook.select())
        
        # Don't allow closing main tab
        if current_index == 0:
            messagebox.showinfo("Info", "The Main Terminal tab cannot be closed")
            return
            
        # Find and remove the session tab
        current_frame = self.notebook.select()
        for sid, tab in list(self.session_tabs.items()):
            if str(tab.frame) == str(current_frame):
                if tab.is_pinned:
                    if not messagebox.askyesno("Confirm", f"Session {sid} is pinned. Close anyway?"):
                        return
                        
                self.notebook.forget(tab.frame)
                del self.session_tabs[sid]
                messagebox.showinfo("Success", f"Session {sid} tab closed")
                return
                
    def _close_unpinned_tabs(self):
        """Close all unpinned session tabs."""
        if not messagebox.askyesno("Confirm", "Close all unpinned tabs?"):
            return
            
        closed_count = 0
        for sid, tab in list(self.session_tabs.items()):
            if not tab.is_pinned:
                self.notebook.forget(tab.frame)
                del self.session_tabs[sid]
                closed_count += 1
                
        messagebox.showinfo("Success", f"Closed {closed_count} unpinned tab(s)")
        
    def _update_gui(self):
        """Update GUI with queued data (runs in main thread) - optimized."""
        # Flush any pending display batch first
        if self.display_batch and not self.display_update_pending:
            self._flush_display_batch()
        
        # Process all queued items in a batch
        updates_processed = 0
        max_updates_per_cycle = 100  # Limit updates to prevent GUI freeze
        
        try:
            while updates_processed < max_updates_per_cycle:
                item = self.gui_queue.get_nowait()
                
                if item[0] == 'data':
                    data = item[1]
                    self._display_received_data(data)
                    
                elif item[0] == 'session':
                    session = item[1]
                    event_type = item[2]
                    self._display_session_event(session, event_type)
                
                updates_processed += 1
                    
        except queue.Empty:
            pass
        
        # Flush display batch after processing queue items
        if self.display_batch:
            self._flush_display_batch()
        
        # Perform auto-scroll ONCE per update cycle instead of per data packet
        if self.autoscroll_var.get() and updates_processed > 0:
            try:
                self.data_display.see(tk.END)
                # Also scroll current session tab if exists
                if self.interface and self.interface.current_session:
                    session_id = self.interface.current_session.session_id
                    if session_id in self.session_tabs:
                        self.session_tabs[session_id].data_display.see(tk.END)
            except tk.TclError:
                pass  # Widget might have been destroyed
            
        # Update status (throttled - only update every other cycle for performance)
        if hasattr(self, '_update_counter'):
            self._update_counter += 1
        else:
            self._update_counter = 0
        
        if self._update_counter % 2 == 0:  # Update every 200ms instead of 100ms
            self._update_status_display()
        
        # Cleanup old data every 50 cycles (5 seconds) to prevent memory buildup
        if self._update_counter % 50 == 0:
            self._cleanup_old_data()
            
        # Schedule next update
        self.root.after(100, self._update_gui)
    
    def _update_status_display(self):
        """Update status display (separated for performance)."""
        try:
            if self.interface and self.interface.current_session:
                session = self.interface.current_session
                
                # Update labels
                self.session_label.configure(
                    text=f"Session {session.session_id}",
                    foreground="green"
                )
                
                duration = session.get_duration()
                hours = int(duration // 3600)
                minutes = int((duration % 3600) // 60)
                seconds = int(duration % 60)
                self.duration_label.configure(text=f"{hours}:{minutes:02d}:{seconds:02d}")
                
                self.rx_label.configure(text=f"{session.bytes_received} bytes")
                self.tx_label.configure(text=f"{session.bytes_sent} bytes")
                
                # Update current session tab stats if it exists
                if session.session_id in self.session_tabs:
                    self.session_tabs[session.session_id].update_stats()
            else:
                self.session_label.configure(
                    text="No active session",
                    foreground="gray"
                )
        except Exception:
            pass  # Ignore errors in status update
        
    def _display_received_data(self, data: bytes):
        """Display received data in the text widget with proper line buffering (optimized and robust)."""
        if not data:
            return
        
        try:
            decoded_text = data.decode('utf-8', errors='replace')
        except Exception:
            try:
                decoded_text = data.hex(' ') + '\n'
            except Exception:
                return  # Skip corrupted data
        
        # Process regex capture rules (batched and pauseable)
        if self.capture_rules and not self.capture_paused_var.get():
            try:
                self.capture_buffer += decoded_text
                self.capture_counter += 1
                
                # Process regex rules in batches to improve performance
                if self.capture_counter >= self.capture_batch_size or len(self.capture_buffer) >= self.capture_buffer_max:
                    self._process_capture_rules(self.capture_buffer)
                    # Keep last 1000 chars in case patterns span packet boundaries
                    self.capture_buffer = self.capture_buffer[-1000:] if len(self.capture_buffer) > 1000 else ""
                    self.capture_counter = 0
            except Exception:
                pass  # Don't let regex errors break display
        
        # Add to line buffer
        self.line_buffer += decoded_text
        
        # Process complete lines (lines ending with \n)
        while '\n' in self.line_buffer:
            line, self.line_buffer = self.line_buffer.split('\n', 1)
            line += '\n'  # Add back the newline
            
            # Get timestamp for this line (only once per line)
            if self.last_timestamp is None:
                self.last_timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            
            # Display the complete line
            self._display_line(line, self.last_timestamp, is_rx=True)
            
            # Reset timestamp for next line
            self.last_timestamp = None
        
        # If buffer has data but no newline, it's a partial line - get timestamp once
        if self.line_buffer and self.last_timestamp is None:
            self.last_timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    
    def _display_line(self, line: str, timestamp: str, is_rx: bool = True):
        """Display a single complete line with proper formatting (optimized with batching)."""
        # Build the formatted line with prefix
        prefix_parts = []
        
        if self.timestamp_var.get():
            prefix_parts.append((f"[{timestamp}] ", "timestamp"))
        
        prefix_parts.append(("RX: " if is_rx else "TX: ", "rx" if is_rx else "tx"))
        
        # Calculate indent width for continuation lines
        indent_width = sum(len(text) for text, _ in prefix_parts)
        indent = ' ' * indent_width
        
        # Handle hex display mode
        if self.hex_display_var.get():
            try:
                hex_data = line.encode('utf-8').hex(' ')
                content = hex_data + '\n'
            except Exception:
                content = line
        else:
            content = line
        
        # Split content into lines for proper indentation
        content_lines = content.split('\n')
        
        # Batch display updates for main terminal
        for text, tag in prefix_parts:
            self.display_batch.append((text, tag))
        self.display_batch.append((content_lines[0] + '\n', None))
        
        # Display continuation lines with indentation (if any)
        if len(content_lines) > 1:
            for continuation_line in content_lines[1:]:
                if continuation_line:  # Skip empty lines at the end
                    self.display_batch.append((indent + continuation_line + '\n', None))
        
        # Schedule batch update if not already pending
        if not self.display_update_pending and len(self.display_batch) > 20:
            self.display_update_pending = True
            self.root.after(10, self._flush_display_batch)
        
        # Also display in current session tab if it exists
        if self.interface and self.interface.current_session:
            session_id = self.interface.current_session.session_id
            if session_id in self.session_tabs:
                tab = self.session_tabs[session_id]
                
                # Display with same formatting in session tab
                for text, tag in prefix_parts:
                    tab.append_text(text, tag)
                tab.append_text(content_lines[0] + '\n', None)
                
                if len(content_lines) > 1:
                    for continuation_line in content_lines[1:]:
                        if continuation_line:
                            tab.append_text(indent + continuation_line + '\n', None)
                
    def _display_session_event(self, session: SerialSession, event_type: str):
        """Display session start/end events."""
        if event_type == 'start':
            # Display in main terminal first
            msg = f"\n{'='*80}\n"
            msg += f"SESSION {session.session_id} STARTED\n"
            msg += f"Port: {session.port} | Baudrate: {session.baudrate}\n"
            msg += f"Time: {session.start_time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            msg += f"{'='*80}\n\n"
            self._append_to_display(msg, "session")
            
            # Create new tab for this session (after displaying the message)
            self._create_session_tab(session)
            
        elif event_type == 'end':
            msg = f"\n{'='*80}\n"
            msg += f"SESSION {session.session_id} ENDED\n"
            msg += f"Duration: {session.get_duration():.2f} seconds\n"
            msg += f"RX: {session.bytes_received} bytes | TX: {session.bytes_sent} bytes\n"
            msg += f"{'='*80}\n\n"
            
            # Display in main terminal
            self._append_to_display(msg, "session")
            
            # Display in session tab if it exists
            if session.session_id in self.session_tabs:
                self.session_tabs[session.session_id].append_text(msg, "session")
            
    def _append_to_display(self, text: str, tag: Optional[str] = None):
        """Append text to the data display widget (optimized)."""
        try:
            self.data_display.configure(state='normal')
            if tag:
                self.data_display.insert(tk.END, text, tag)
            else:
                self.data_display.insert(tk.END, text)
            
            # Limit buffer size for performance - keep only last N lines
            line_count = int(self.data_display.index('end-1c').split('.')[0])
            if line_count > self.max_display_buffer_lines:
                # Delete oldest lines (keep last max_display_buffer_lines)
                lines_to_delete = line_count - self.max_display_buffer_lines
                self.data_display.delete('1.0', f'{lines_to_delete}.0')
            
            self.data_display.configure(state='disabled')
        except tk.TclError:
            pass  # Widget might have been destroyed
        
        # Note: Auto-scroll is now handled in _update_gui to reduce scroll operations
    
    def _flush_display_batch(self):
        """Flush batched display updates to improve performance."""
        if not self.display_batch:
            self.display_update_pending = False
            return
        
        try:
            self.data_display.configure(state='normal')
            
            # Insert all batched items at once
            for text, tag in self.display_batch:
                if tag:
                    self.data_display.insert(tk.END, text, tag)
                else:
                    self.data_display.insert(tk.END, text)
            
            # Limit buffer size for performance
            line_count = int(self.data_display.index('end-1c').split('.')[0])
            if line_count > self.max_display_buffer_lines:
                lines_to_delete = line_count - self.max_display_buffer_lines
                self.data_display.delete('1.0', f'{lines_to_delete}.0')
            
            self.data_display.configure(state='disabled')
            
            # Clear batch
            self.display_batch.clear()
            self.display_update_pending = False
            
        except tk.TclError:
            pass  # Widget might have been destroyed
        
    def _save_log(self):
        """Save the current tab's log to a file."""
        current_index = self.notebook.index(self.notebook.select())
        
        # Determine which display to save
        if current_index == 0:
            display = self.data_display
            default_name = f"main_terminal_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        else:
            # Find the session tab
            current_frame = self.notebook.select()
            session_id = None
            display = None
            for sid, tab in self.session_tabs.items():
                if str(tab.frame) == str(current_frame):
                    session_id = sid
                    display = tab.data_display
                    break
            
            if display is None:
                messagebox.showerror("Error", "Could not find current tab")
                return
                
            default_name = f"session_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            initialfile=default_name
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(display.get('1.0', tk.END))
                messagebox.showinfo("Success", f"Log saved to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save log: {e}")
                
    def _clear_log(self):
        """Clear the current tab's data display."""
        if not messagebox.askyesno("Clear Log", "Are you sure you want to clear this tab?"):
            return
            
        current_index = self.notebook.index(self.notebook.select())
        
        if current_index == 0:
            # Clear main terminal
            self.data_display.configure(state='normal')
            self.data_display.delete('1.0', tk.END)
            self.data_display.configure(state='disabled')
        else:
            # Clear session tab
            current_frame = self.notebook.select()
            for sid, tab in self.session_tabs.items():
                if str(tab.frame) == str(current_frame):
                    tab.data_display.configure(state='normal')
                    tab.data_display.delete('1.0', tk.END)
                    tab.data_display.configure(state='disabled')
                    break
            
    def _show_session_history(self):
        """Show a window with session history."""
        if not self.interface or not self.interface.sessions:
            messagebox.showinfo("Session History", "No sessions recorded")
            return
            
        # Create new window
        history_window = tk.Toplevel(self.root)
        history_window.title("Session History")
        history_window.geometry("600x400")
        
        # Create treeview
        tree = ttk.Treeview(
            history_window,
            columns=("ID", "Start", "Duration", "RX", "TX"),
            show="headings"
        )
        
        tree.heading("ID", text="Session")
        tree.heading("Start", text="Start Time")
        tree.heading("Duration", text="Duration (s)")
        tree.heading("RX", text="RX Bytes")
        tree.heading("TX", text="TX Bytes")
        
        tree.column("ID", width=80)
        tree.column("Start", width=150)
        tree.column("Duration", width=100)
        tree.column("RX", width=100)
        tree.column("TX", width=100)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(history_window, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        # Populate tree
        for session in self.interface.sessions:
            tree.insert("", tk.END, values=(
                session.session_id,
                session.start_time.strftime("%Y-%m-%d %H:%M:%S"),
                f"{session.get_duration():.2f}",
                session.bytes_received,
                session.bytes_sent
            ))
            
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
    def _add_capture_rule(self):
        """Add a new regex capture rule."""
        # Create dialog for adding rule
        dialog = tk.Toplevel(self.root)
        dialog.title("Add Capture Rule")
        dialog.geometry("500x200")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Rule name
        ttk.Label(dialog, text="Rule Name:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)
        name_entry = ttk.Entry(dialog, width=40)
        name_entry.grid(row=0, column=1, padx=10, pady=5)
        name_entry.insert(0, f"Capture {len(self.capture_rules) + 1}")
        
        # Regex pattern
        ttk.Label(dialog, text="Regex Pattern:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        pattern_entry = ttk.Entry(dialog, width=40)
        pattern_entry.grid(row=1, column=1, padx=10, pady=5)
        
        # Help text
        help_text = "Use capture groups () to extract values.\nExample: Loop Time: ([\\d.]+) ms"
        ttk.Label(dialog, text=help_text, foreground="gray").grid(row=2, column=0, columnspan=2, padx=10, pady=5)
        
        # Error label
        error_label = ttk.Label(dialog, text="", foreground="red")
        error_label.grid(row=3, column=0, columnspan=2, padx=10, pady=5)
        
        def add_rule():
            name = name_entry.get().strip()
            pattern = pattern_entry.get().strip()
            
            if not name or not pattern:
                error_label.config(text="Please fill in both fields")
                return
                
            # Try to compile regex
            try:
                compiled_regex = re.compile(pattern)
            except re.error as e:
                error_label.config(text=f"Invalid regex: {e}")
                return
                
            # Create rule widget
            self._create_capture_rule_widget(name, pattern, compiled_regex)
            dialog.destroy()
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=4, column=0, columnspan=2, pady=10)
        
        ttk.Button(button_frame, text="Add", command=add_rule).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)
        
        # Focus on pattern entry
        pattern_entry.focus()
        
    def _create_capture_rule_widget(self, name: str, pattern: str, compiled_regex: re.Pattern):
        """Create a widget for a capture rule in the panel."""
        # Create container frame
        rule_frame = ttk.LabelFrame(self.capture_rules_frame, text=name, padding=5)
        rule_frame.pack(fill=tk.X, pady=5)
        
        # Pattern display (truncated if too long)
        pattern_display = pattern if len(pattern) <= 35 else pattern[:32] + "..."
        ttk.Label(rule_frame, text=f"Pattern: {pattern_display}", font=("Consolas", 8)).pack(anchor=tk.W)
        
        # Value display (larger, highlighted)
        value_label = ttk.Label(
            rule_frame, 
            text="Waiting for match...", 
            font=("Consolas", 11, "bold"),
            foreground="blue"
        )
        value_label.pack(anchor=tk.W, pady=(5, 0))
        
        # Last update timestamp
        timestamp_label = ttk.Label(rule_frame, text="", font=("Consolas", 8), foreground="gray")
        timestamp_label.pack(anchor=tk.W)
        
        # Control buttons frame
        button_frame = ttk.Frame(rule_frame)
        button_frame.pack(fill=tk.X, pady=(5, 0))
        
        # Remove button
        remove_btn = ttk.Button(
            button_frame, 
            text="Remove", 
            command=lambda: self._remove_capture_rule(rule_frame, rule_dict),
            width=8
        )
        remove_btn.pack(side=tk.RIGHT)
        
        # Store rule info
        rule_dict = {
            'name': name,
            'pattern': pattern,
            'compiled_regex': compiled_regex,
            'value_label': value_label,
            'timestamp_label': timestamp_label,
            'frame': rule_frame,
            'last_value': None  # Cache last matched value to avoid redundant UI updates
        }
        self.capture_rules.append(rule_dict)
        
    def _remove_capture_rule(self, frame: ttk.LabelFrame, rule_dict: Dict):
        """Remove a capture rule."""
        frame.destroy()
        if rule_dict in self.capture_rules:
            self.capture_rules.remove(rule_dict)
            
    def _process_capture_rules(self, text: str):
        """Process text against all capture rules and update displays (optimized with caching)."""
        if not text or not self.capture_rules:
            return
            
        for rule in self.capture_rules:
            try:
                # Use cached compiled regex (already compiled when rule was created)
                match = rule['compiled_regex'].search(text)
                if match:
                    # Extract captured value(s)
                    if match.groups():
                        # Use first capture group
                        value = match.group(1)
                    else:
                        # Use entire match if no groups
                        value = match.group(0)
                    
                    # Only update UI if value has changed (avoid redundant updates)
                    if rule.get('last_value') != value:
                        rule['last_value'] = value
                        
                        # Update the label
                        rule['value_label'].config(text=value, foreground="green")
                        
                        # Update timestamp
                        timestamp = datetime.now().strftime("%H:%M:%S")
                        rule['timestamp_label'].config(text=f"Updated: {timestamp}")
            except Exception:
                # Silently ignore errors in regex processing
                pass
    
    def _show_about(self):
        """Show about dialog."""
        about_text = """Serial Interface Application
Version 2.2

A serial communication tool with automatic session detection.
Sessions are tracked based on port disconnect/reconnect events.

Features:
• Tabbed interface (Main + up to 10 session tabs)
• Pin/close tabs manually
• Regex capture panel for live data monitoring
• Automatic session tracking
• Data logging with timestamps
• Hex/ASCII display modes
• Auto-reconnect capability
• Session history and statistics
• Settings auto-save/restore
• Export/Import configuration

Settings saved to: serial_interface_settings.json

© 2026"""
        messagebox.showinfo("About", about_text)
        
    def _on_closing(self):
        """Handle window close event."""
        # Save settings before closing
        self._save_settings()
        
        if self.is_running:
            if messagebox.askokcancel("Quit", "Close connection and exit?"):
                self._disconnect()
                self.root.destroy()
        else:
            self.root.destroy()
    
    def _save_settings(self):
        """Save current settings to JSON file."""
        try:
            settings = {
                'window_geometry': self.root.geometry(),
                'last_port': self.port_var.get() if hasattr(self, 'port_var') else "",
                'last_baudrate': self.baudrate_var.get() if hasattr(self, 'baudrate_var') else "115200",
                'auto_reconnect': self.auto_reconnect_var.get() if hasattr(self, 'auto_reconnect_var') else True,
                'line_ending': self.line_ending_var.get() if hasattr(self, 'line_ending_var') else "\\n",
                'timestamp_enabled': self.timestamp_var.get() if hasattr(self, 'timestamp_var') else True,
                'hex_display': self.hex_display_var.get() if hasattr(self, 'hex_display_var') else False,
                'autoscroll': self.autoscroll_var.get() if hasattr(self, 'autoscroll_var') else True,
                'capture_paused': self.capture_paused_var.get() if hasattr(self, 'capture_paused_var') else False,
                'capture_rules': [
                    {
                        'name': rule['name'],
                        'pattern': rule['pattern']
                    }
                    for rule in self.capture_rules
                ]
            }
            
            with open(self.settings_file, 'w') as f:
                json.dump(settings, f, indent=2)
                
        except Exception as e:
            print(f"Failed to save settings: {e}")
    
    def _load_settings(self):
        """Load settings from JSON file."""
        if not self.settings_file.exists():
            return
        
        try:
            with open(self.settings_file, 'r') as f:
                settings = json.load(f)
            
            # Restore window geometry
            if 'window_geometry' in settings:
                try:
                    self.root.geometry(settings['window_geometry'])
                except Exception:
                    pass
            
            # Restore last used port and baudrate
            if 'last_port' in settings and settings['last_port']:
                self.port_var.set(settings['last_port'])
            
            if 'last_baudrate' in settings:
                self.baudrate_var.set(settings['last_baudrate'])
            
            # Restore checkbox settings
            if 'auto_reconnect' in settings:
                self.auto_reconnect_var.set(settings['auto_reconnect'])
            
            if 'line_ending' in settings:
                self.line_ending_var.set(settings['line_ending'])
            
            if 'timestamp_enabled' in settings:
                self.timestamp_var.set(settings['timestamp_enabled'])
            
            if 'hex_display' in settings:
                self.hex_display_var.set(settings['hex_display'])
            
            if 'autoscroll' in settings:
                self.autoscroll_var.set(settings['autoscroll'])
            
            if 'capture_paused' in settings:
                self.capture_paused_var.set(settings['capture_paused'])
            
            # Restore regex capture rules
            if 'capture_rules' in settings:
                for rule_data in settings['capture_rules']:
                    try:
                        name = rule_data['name']
                        pattern = rule_data['pattern']
                        compiled_regex = re.compile(pattern)
                        self._create_capture_rule_widget(name, pattern, compiled_regex)
                    except Exception as e:
                        print(f"Failed to restore capture rule '{rule_data.get('name', 'unknown')}': {e}")
                        
        except Exception as e:
            print(f"Failed to load settings: {e}")
    
    def _export_settings(self):
        """Export current settings to a custom JSON file."""
        filepath = filedialog.asksaveasfilename(
            title="Export Settings",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile="serial_interface_settings_export.json"
        )
        
        if filepath:
            try:
                settings = {
                    'window_geometry': self.root.geometry(),
                    'last_port': self.port_var.get(),
                    'last_baudrate': self.baudrate_var.get(),
                    'auto_reconnect': self.auto_reconnect_var.get(),
                    'line_ending': self.line_ending_var.get(),
                    'timestamp_enabled': self.timestamp_var.get(),
                    'hex_display': self.hex_display_var.get(),
                    'autoscroll': self.autoscroll_var.get(),
                    'capture_paused': self.capture_paused_var.get(),
                    'capture_rules': [
                        {
                            'name': rule['name'],
                            'pattern': rule['pattern']
                        }
                        for rule in self.capture_rules
                    ]
                }
                
                with open(filepath, 'w') as f:
                    json.dump(settings, f, indent=2)
                
                messagebox.showinfo("Success", f"Settings exported to:\n{filepath}")
                
            except Exception as e:
                messagebox.showerror("Export Error", f"Failed to export settings:\n{e}")
    
    def _import_settings(self):
        """Import settings from a custom JSON file."""
        filepath = filedialog.askopenfilename(
            title="Import Settings",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if filepath:
            try:
                with open(filepath, 'r') as f:
                    settings = json.load(f)
                
                # Restore all settings
                if 'window_geometry' in settings:
                    try:
                        self.root.geometry(settings['window_geometry'])
                    except Exception:
                        pass
                
                if 'last_port' in settings:
                    self.port_var.set(settings['last_port'])
                
                if 'last_baudrate' in settings:
                    self.baudrate_var.set(settings['last_baudrate'])
                
                if 'auto_reconnect' in settings:
                    self.auto_reconnect_var.set(settings['auto_reconnect'])
                
                if 'line_ending' in settings:
                    self.line_ending_var.set(settings['line_ending'])
                
                if 'timestamp_enabled' in settings:
                    self.timestamp_var.set(settings['timestamp_enabled'])
                
                if 'hex_display' in settings:
                    self.hex_display_var.set(settings['hex_display'])
                
                if 'autoscroll' in settings:
                    self.autoscroll_var.set(settings['autoscroll'])
                
                if 'capture_paused' in settings:
                    self.capture_paused_var.set(settings['capture_paused'])
                
                # Clear existing capture rules
                for rule in list(self.capture_rules):
                    rule['frame'].destroy()
                self.capture_rules.clear()
                
                # Restore regex capture rules
                if 'capture_rules' in settings:
                    for rule_data in settings['capture_rules']:
                        try:
                            name = rule_data['name']
                            pattern = rule_data['pattern']
                            compiled_regex = re.compile(pattern)
                            self._create_capture_rule_widget(name, pattern, compiled_regex)
                        except Exception as e:
                            print(f"Failed to restore capture rule '{rule_data.get('name', 'unknown')}': {e}")
                
                messagebox.showinfo("Success", "Settings imported successfully!")
                
            except Exception as e:
                messagebox.showerror("Import Error", f"Failed to import settings:\n{e}")
                
    def _toggle_capture_pause(self):
        """Toggle regex capture pause state."""
        if self.capture_paused_var.get():
            # Paused - show indication
            self._append_to_display("\n⏸ Regex capture PAUSED\n", "session")
        else:
            # Resumed - show indication
            self._append_to_display("\n▶ Regex capture RESUMED\n", "session")
    
    def _cleanup_old_data(self):
        """Periodically cleanup old data to prevent memory issues (called less frequently)."""
        try:
            # Trim capture buffer if too large
            if len(self.capture_buffer) > self.capture_buffer_max * 2:
                self.capture_buffer = self.capture_buffer[-self.capture_buffer_max:]
            
            # Trim line buffer if too large (should rarely happen)
            if len(self.line_buffer) > 10000:
                self.line_buffer = self.line_buffer[-5000:]
        except Exception:
            pass


def main():
    """Main entry point for the GUI application."""
    try:
        root = tk.Tk()
        
        # Try to use modern theme
        try:
            root.tk.call("source", "azure.tcl")
            root.tk.call("set_theme", "light")
        except Exception:
            pass  # Use default theme if Azure theme not available
            
        app = SerialInterfaceGUI(root)
        
        # Auto-refresh ports on startup (with delay to let GUI initialize)
        root.after(500, app._refresh_ports)
        
        root.mainloop()
        
    except Exception as e:
        print(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        input("Press Enter to exit...")


if __name__ == "__main__":
    main()
