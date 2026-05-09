import os
import queue
import socket
import tempfile
import threading
import time
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

BUFFER_SIZE = 64 * 1024
DEFAULT_PORT = 12345
DEFAULT_SERVER_IP = "127.0.0.1"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

COLORS = {
    "bg": "#0B1120",
    "panel": "#101827",
    "panel_alt": "#0F172A",
    "panel_soft": "#162033",
    "border": "#243244",
    "text": "#E5E7EB",
    "muted": "#94A3B8",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "success": "#22C55E",
    "danger": "#EF4444",
    "warning": "#F59E0B",
    "input_bg": "#F8FAFC",
    "input_fg": "#111827",
    "bubble_in": "#1F2937",
    "bubble_out": "#2563EB",
    "bubble_system": "#172033",
}

FONT = "Segoe UI"
HOST_NAME = "Adam"
DEFAULT_PROFILE_NAME = "Karim"



class MessageArea(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["panel_alt"], highlightthickness=1, highlightbackground=COLORS["border"])
        self.canvas = tk.Canvas(self, bg=COLORS["panel_alt"], highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.container = tk.Frame(self.canvas, bg=COLORS["panel_alt"])
        self.window_id = self.canvas.create_window((0, 0), window=self.container, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.container.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_frame_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def _on_mousewheel(self, event):
        try:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass

    def add_message(self, text, kind="system", title="", timestamp=None):
        row = tk.Frame(self.container, bg=COLORS["panel_alt"])
        row.pack(fill=tk.X, padx=14, pady=8)

        if kind == "outgoing":
            anchor = "e"
            bubble_color = COLORS["bubble_out"]
            fg = "white"
        elif kind == "incoming":
            anchor = "w"
            bubble_color = COLORS["bubble_in"]
            fg = COLORS["text"]
        else:
            anchor = "center"
            bubble_color = COLORS["bubble_system"]
            fg = COLORS["text"]

        bubble = tk.Frame(row, bg=bubble_color, padx=12, pady=10)
        if anchor == "e":
            bubble.pack(anchor="e")
        elif anchor == "w":
            bubble.pack(anchor="w")
        else:
            bubble.pack(anchor="center")

        if title:
            tk.Label(
                bubble,
                text=title,
                font=(FONT, 9, "bold"),
                fg="#BFDBFE" if kind != "system" else COLORS["muted"],
                bg=bubble_color,
            ).pack(anchor="w")

        tk.Label(
            bubble,
            text=text,
            font=(FONT, 11),
            fg=fg,
            bg=bubble_color,
            justify=tk.LEFT,
            wraplength=620,
        ).pack(anchor="w")

        if timestamp:
            tk.Label(
                bubble,
                text=timestamp,
                font=(FONT, 8),
                fg=COLORS["muted"],
                bg=bubble_color,
            ).pack(anchor="e", pady=(6, 0))

        self.update_idletasks()
        self.canvas.yview_moveto(1.0)


class ClientApp:
    def __init__(self):
        self.window = tk.Tk()
        self.window.title("NovaTalk - Karim")
        self.window.geometry("1180x760")
        self.window.minsize(980, 680)
        self.window.configure(bg=COLORS["bg"])
        self.window.protocol("WM_DELETE_WINDOW", self.close_app)

        self.client_socket = None
        self.receiver_thread = None
        self.connection_token = 0
        self.running = True
        self.client_id = None
        self.ui_queue = queue.Queue()

        self.server_ip_var = tk.StringVar(value=DEFAULT_SERVER_IP)
        self.status_var = tk.StringVar(value="Disconnected")
        self.target_var = tk.StringVar(value="Private")
        self.profile_name = DEFAULT_PROFILE_NAME
        self.client_id_var = tk.StringVar(value=f"Profile: {self.profile_name}")

        self._configure_style()
        self._apply_icon()
        self._build_ui()
        self.window.after(60, self.process_ui_queue)


    def _apply_icon(self):
        try:
            icon_png = os.path.join(BASE_DIR, "novatalk_icon.png")
            icon_ico = os.path.join(BASE_DIR, "novatalk_icon.ico")
            if os.path.exists(icon_png):
                self._icon_image = tk.PhotoImage(file=icon_png)
                self.window.iconphoto(True, self._icon_image)
            if os.path.exists(icon_ico):
                try:
                    self.window.iconbitmap(icon_ico)
                except Exception:
                    pass
        except Exception:
            pass

    def _configure_style(self):
        style = ttk.Style(self.window)
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground=COLORS["input_bg"],
            background=COLORS["input_bg"],
            foreground=COLORS["input_fg"],
            bordercolor=COLORS["border"],
            lightcolor=COLORS["border"],
            darkcolor=COLORS["border"],
            arrowcolor=COLORS["input_fg"],
            padding=8,
        )
        style.map("TCombobox", fieldbackground=[("readonly", COLORS["input_bg"])])

    def _build_ui(self):
        main = tk.Frame(self.window, bg=COLORS["bg"])
        main.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(1, weight=1)

        sidebar = tk.Frame(main, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["border"])
        sidebar.grid(row=0, column=0, rowspan=3, sticky="nsw", padx=(0, 14))
        sidebar.configure(width=300)
        sidebar.grid_propagate(False)

        tk.Label(sidebar, text=self.profile_name, font=(FONT, 20, "bold"), fg=COLORS["text"], bg=COLORS["panel"]).pack(anchor="w", padx=18, pady=(20, 6))
        tk.Label(sidebar, text="Online on NovaTalk", font=(FONT, 10), fg=COLORS["muted"], bg=COLORS["panel"]).pack(anchor="w", padx=18)

        badge_wrap = tk.Frame(sidebar, bg=COLORS["panel"])
        badge_wrap.pack(fill=tk.X, padx=18, pady=(18, 10))
        self.status_badge = tk.Label(badge_wrap, textvariable=self.status_var, font=(FONT, 10, "bold"), fg="white", bg=COLORS["danger"], padx=10, pady=7)
        self.status_badge.pack(anchor="w")

        conn = tk.Frame(sidebar, bg=COLORS["panel_soft"], highlightthickness=1, highlightbackground=COLORS["border"])
        conn.pack(fill=tk.X, padx=18, pady=10)
        tk.Label(conn, text="Workspace", font=(FONT, 11, "bold"), fg=COLORS["text"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(12, 8))
        tk.Label(conn, text="Connection", font=(FONT, 9, "bold"), fg=COLORS["muted"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14)
        self.server_entry = tk.Entry(conn, textvariable=self.server_ip_var, font=(FONT, 11), fg=COLORS["input_fg"], bg=COLORS["input_bg"], relief="flat", bd=0, readonlybackground=COLORS["input_bg"], state="readonly")
        self.server_entry.pack(fill=tk.X, padx=14, pady=(6, 10), ipady=8)
        tk.Label(conn, textvariable=self.client_id_var, font=(FONT, 10), fg=COLORS["muted"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(0, 10))
        btn_row = tk.Frame(conn, bg=COLORS["panel_soft"])
        btn_row.pack(fill=tk.X, padx=14, pady=(0, 14))
        self._create_button(btn_row, "Join", self.connect_to_server, COLORS["accent"]).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self._create_button(btn_row, "Leave", self.disconnect_from_server, COLORS["danger"]).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(6, 0))

        options = tk.Frame(sidebar, bg=COLORS["panel_soft"], highlightthickness=1, highlightbackground=COLORS["border"])
        options.pack(fill=tk.X, padx=18, pady=10)
        tk.Label(options, text="Visibility", font=(FONT, 11, "bold"), fg=COLORS["text"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(12, 6))
        self.target_combobox = ttk.Combobox(options, textvariable=self.target_var, values=("Private", "Everyone"), state="readonly", font=(FONT, 10))
        self.target_combobox.pack(fill=tk.X, padx=14, pady=(0, 14))

        transfers = tk.Frame(sidebar, bg=COLORS["panel_soft"], highlightthickness=1, highlightbackground=COLORS["border"])
        transfers.pack(fill=tk.X, padx=18, pady=10)
        tk.Label(transfers, text="Sharing", font=(FONT, 11, "bold"), fg=COLORS["text"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(12, 8))
        self._create_button(transfers, "Send file", self.send_file, COLORS["panel_alt"]).pack(fill=tk.X, padx=14, pady=4)
        self._create_button(transfers, "Send folder", self.send_folder, COLORS["panel_alt"]).pack(fill=tk.X, padx=14, pady=(4, 14))

        chat_wrap = tk.Frame(main, bg=COLORS["bg"])
        chat_wrap.grid(row=0, column=1, rowspan=2, sticky="nsew")
        chat_wrap.grid_rowconfigure(1, weight=1)
        chat_wrap.grid_columnconfigure(0, weight=1)

        chat_header = tk.Frame(chat_wrap, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["border"])
        chat_header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        tk.Label(chat_header, text="Messages", font=(FONT, 16, "bold"), fg=COLORS["text"], bg=COLORS["panel"]).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(chat_header, text="A cleaner, more realistic messaging experience", font=(FONT, 10), fg=COLORS["muted"], bg=COLORS["panel"]).pack(anchor="w", padx=16, pady=(0, 14))

        self.message_area = MessageArea(chat_wrap)
        self.message_area.grid(row=1, column=0, sticky="nsew")

        composer = tk.Frame(main, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["border"])
        composer.grid(row=2, column=1, sticky="ew", pady=(14, 0))
        composer.grid_columnconfigure(0, weight=1)

        self.entry = tk.Entry(composer, font=(FONT, 12), fg=COLORS["input_fg"], bg=COLORS["input_bg"], relief="flat", bd=0, insertbackground=COLORS["input_fg"])
        self.entry.grid(row=0, column=0, sticky="ew", padx=(16, 10), pady=16, ipady=11)
        self.entry.bind("<Return>", lambda _event: self.send_message())
        self._create_button(composer, "Send", self.send_message, COLORS["accent"]).grid(row=0, column=1, padx=(0, 16), pady=16)

        self.message_area.add_message("Ready to chat.", kind="system", title="NovaTalk", timestamp=self.now())

    def _create_button(self, parent, text, command, color):
        return tk.Button(parent, text=text, command=command, font=(FONT, 10, "bold"), fg="white", bg=color, activeforeground="white", activebackground=COLORS["accent_hover"] if color == COLORS["accent"] else color, relief="flat", bd=0, padx=14, pady=10, cursor="hand2")

    def now(self):
        return time.strftime("%H:%M")

    def ui_call(self, func, *args, **kwargs):
        self.ui_queue.put((func, args, kwargs))

    def process_ui_queue(self):
        while True:
            try:
                func, args, kwargs = self.ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                func(*args, **kwargs)
            except Exception:
                pass
        if self.running:
            self.window.after(60, self.process_ui_queue)

    def set_status(self, text, level="danger"):
        self.status_var.set(text)
        color = {"success": COLORS["success"], "danger": COLORS["danger"], "warning": COLORS["warning"]}.get(level, COLORS["danger"])
        self.status_badge.configure(bg=color)

    def add_chat(self, text, kind="system", title="System"):
        self.message_area.add_message(text, kind=kind, title=title, timestamp=self.now())

    def connect_to_server(self):
        if self.client_socket:
            messagebox.showinfo("Already online", "You are already connected to the workspace.")
            return
        server_ip = self.server_ip_var.get().strip() or DEFAULT_SERVER_IP
        token = self.connection_token + 1
        try:
            client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client_socket.settimeout(5)
            client_socket.connect((server_ip, DEFAULT_PORT))
            client_socket.settimeout(None)
            self.client_socket = client_socket
            self.connection_token = token
            self.set_status(f"Connected to {server_ip}:{DEFAULT_PORT}", "success")
            self.add_chat("You are online", "system", "NovaTalk")
            self.receiver_thread = threading.Thread(target=self.receive_messages, args=(client_socket, token), daemon=True)
            self.receiver_thread.start()
        except OSError as error:
            self.client_socket = None
            self.set_status("Connection failed", "danger")
            self.add_chat(f"Could not join: {error}", "system", "Notice")

    def disconnect_from_server(self, log_event=True):
        socket_to_close = self.client_socket
        if not socket_to_close:
            self.client_id = None
            self.client_id_var.set(f"Profile: {self.profile_name}")
            self.set_status("Disconnected", "danger")
            return
        self.connection_token += 1
        self.client_socket = None
        try:
            socket_to_close.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            socket_to_close.close()
        except OSError:
            pass
        self.client_id = None
        self.client_id_var.set(f"Profile: {self.profile_name}")
        self.set_status("Disconnected", "danger")
        if log_event:
            self.add_chat("You left", "system", "NovaTalk")

    def receive_messages(self, client_socket, token):
        buffer = b""
        while self.running and token == self.connection_token:
            try:
                data = client_socket.recv(BUFFER_SIZE)
                if not data:
                    break
                buffer += data
                while buffer:
                    if buffer.startswith(b"YOUR_PROFILE:") or buffer.startswith(b"YOUR_ID:"):
                        text = buffer.decode(errors="ignore")
                        try:
                            parts = text.split(":")
                            self.client_id = int(parts[1])
                            if len(parts) >= 3 and parts[2].strip():
                                self.profile_name = parts[2].strip()
                                self.ui_call(self.window.title, f"NovaTalk - {self.profile_name}")
                            self.ui_call(self.client_id_var.set, f"Profile: {self.profile_name}")
                            self.ui_call(self.add_chat, f"{self.profile_name} is online", "system", "NovaTalk")
                        except (ValueError, IndexError):
                            self.ui_call(self.add_chat, "Could not read the profile", "system", "Notice")
                        buffer = b""
                    elif buffer.startswith((b"FILE:", b"FOLDER:")):
                        if b"\n" not in buffer:
                            break
                        transfer_type, file_name, save_path, buffer = self.receive_transfer(client_socket, buffer)
                        self.ui_call(self.add_chat, f"Received {file_name}", "incoming", HOST_NAME)
                        self.handle_received_file(file_name, save_path)
                    else:
                        message = buffer.decode(errors="ignore").strip()
                        if message:
                            self.ui_call(self.add_chat, message, "incoming", HOST_NAME)
                        buffer = b""
            except OSError as error:
                if self.running and token == self.connection_token:
                    self.ui_call(self.add_chat, f"Connection ended: {error}", "system", "Notice")
                break
        try:
            client_socket.close()
        except OSError:
            pass
        if token == self.connection_token:
            self.client_socket = None
            self.client_id = None
            self.ui_call(self.client_id_var.set, f"Profile: {self.profile_name}")
            self.ui_call(self.set_status, "Disconnected", "danger")

    def receive_transfer(self, client_socket, buffer):
        header, rest = buffer.split(b"\n", 1)
        parts = header.decode(errors="ignore").split(":", 2)
        if len(parts) != 3:
            raise ValueError("Invalid transfer header")
        transfer_type, file_name, size_text = parts
        file_size = int(size_text)
        save_path = os.path.join(BASE_DIR, f"received_{file_name}")
        written = 0
        overflow = b""
        with open(save_path, "wb") as target_file:
            if rest:
                chunk = rest[:file_size]
                target_file.write(chunk)
                written += len(chunk)
                overflow = rest[file_size:]
            while written < file_size:
                chunk = client_socket.recv(min(BUFFER_SIZE, file_size - written))
                if not chunk:
                    break
                target_file.write(chunk)
                written += len(chunk)
        return transfer_type, file_name, save_path, overflow

    def handle_received_file(self, file_name, save_path):
        if not file_name.lower().endswith(".zip"):
            self.ui_call(self.add_chat, f"Saved file to {save_path}", "system", "File")
            return
        extract_dir = os.path.join(BASE_DIR, os.path.splitext(file_name)[0])
        try:
            self.safe_extract_zip(save_path, extract_dir)
            os.remove(save_path)
            self.ui_call(self.add_chat, f"Extracted archive to {extract_dir}", "system", "File")
        except (OSError, zipfile.BadZipFile, ValueError) as error:
            self.ui_call(self.add_chat, f"Could not open archive: {error}", "system", "Notice")

    def safe_extract_zip(self, zip_path, destination):
        destination = os.path.abspath(destination)
        os.makedirs(destination, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as archive:
            for member in archive.infolist():
                final_path = os.path.abspath(os.path.join(destination, member.filename))
                if final_path != destination and not final_path.startswith(destination + os.sep):
                    raise ValueError("Archive contains an unsafe path")
            archive.extractall(destination)

    def send_message(self):
        message = self.entry.get().strip()
        if not message:
            return
        if not self.client_socket:
            messagebox.showerror("Offline", "Join first.")
            return
        try:
            if self.target_var.get() == "Everyone":
                self.client_socket.sendall(f"BROADCAST:{message}".encode())
                self.add_chat(message, "outgoing", "You")
            else:
                self.client_socket.sendall(message.encode())
                self.add_chat(message, "outgoing", "You")
            self.entry.delete(0, tk.END)
        except OSError as error:
            messagebox.showerror("Send error", f"Failed to send message: {error}")

    def send_file(self):
        if not self.client_socket:
            messagebox.showerror("Offline", "Join first.")
            return
        file_path = filedialog.askopenfilename()
        if not file_path:
            return
        prefix = "BROADCAST_FILE" if self.target_var.get() == "Everyone" else "FILE"
        self.send_file_payload(prefix, file_path, os.path.basename(file_path))

    def send_folder(self):
        if not self.client_socket:
            messagebox.showerror("Offline", "Join first.")
            return
        folder_path = filedialog.askdirectory()
        if not folder_path:
            return
        folder_name = os.path.basename(folder_path.rstrip(os.sep))
        temp_zip_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".zip") as temp_file:
                temp_zip_path = temp_file.name
            with zipfile.ZipFile(temp_zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for root, _, files in os.walk(folder_path):
                    for file_name in files:
                        full_path = os.path.join(root, file_name)
                        relative_path = os.path.relpath(full_path, folder_path)
                        archive.write(full_path, os.path.join(folder_name, relative_path))
            prefix = "BROADCAST_FOLDER" if self.target_var.get() == "Everyone" else "FOLDER"
            self.send_file_payload(prefix, temp_zip_path, f"{folder_name}.zip")
        except (OSError, zipfile.BadZipFile) as error:
            messagebox.showerror("Folder error", f"Failed to prepare folder: {error}")
        finally:
            if temp_zip_path and os.path.exists(temp_zip_path):
                os.unlink(temp_zip_path)

    def send_file_payload(self, prefix, file_path, transfer_name):
        try:
            file_size = os.path.getsize(file_path)
            header = f"{prefix}:{transfer_name}:{file_size}".encode()
            self.client_socket.sendall(header + b"\n")
            with open(file_path, "rb") as source_file:
                while True:
                    chunk = source_file.read(BUFFER_SIZE)
                    if not chunk:
                        break
                    self.client_socket.sendall(chunk)
            self.add_chat(f"Shared {transfer_name}", "outgoing", "You")
        except OSError as error:
            messagebox.showerror("Transfer error", f"Failed to send file: {error}")

    def close_app(self):
        self.running = False
        self.disconnect_from_server(log_event=False)
        self.window.destroy()


if __name__ == "__main__":
    app = ClientApp()
    app.window.mainloop()
