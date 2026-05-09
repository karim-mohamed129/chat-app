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
HOST = "127.0.0.1"
PORT = 12345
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
    "bubble_in": "#172554",
    "bubble_out": "#1E3A8A",
    "bubble_system": "#1F2937",
}

FONT = "Segoe UI"
HOST_NAME = "Adam"
PERSON_NAMES = ["Karim"]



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
            fg = "white"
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
                fg=COLORS["muted"] if kind == "system" else "#BFDBFE",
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


class ServerApp:
    def __init__(self):
        self.window = tk.Tk()
        self.window.title("NovaTalk - Adam")
        self.window.geometry("1180x760")
        self.window.minsize(980, 680)
        self.window.configure(bg=COLORS["bg"])
        self.window.protocol("WM_DELETE_WINDOW", self.close_app)

        self.server_socket = None
        self.connected_clients = {}
        self.client_counter = 1
        self.running = True
        self.ui_queue = queue.Queue()

        self.status_var = tk.StringVar(value="Starting")
        self.clients_var = tk.StringVar(value="0 online")
        self.target_var = tk.StringVar(value="Everyone")

        self._configure_style()
        self._apply_icon()
        self._build_ui()
        self.window.after(60, self.process_ui_queue)
        self.start_server()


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
        sidebar.configure(width=280)
        sidebar.grid_propagate(False)

        tk.Label(sidebar, text=HOST_NAME, font=(FONT, 20, "bold"), fg=COLORS["text"], bg=COLORS["panel"]).pack(anchor="w", padx=18, pady=(20, 6))
        tk.Label(sidebar, text="Online on NovaTalk", font=(FONT, 10), fg=COLORS["muted"], bg=COLORS["panel"]).pack(anchor="w", padx=18)

        badge_wrap = tk.Frame(sidebar, bg=COLORS["panel"])
        badge_wrap.pack(fill=tk.X, padx=18, pady=(18, 10))
        self.status_badge = tk.Label(badge_wrap, textvariable=self.status_var, font=(FONT, 10, "bold"), fg="white", bg=COLORS["warning"], padx=10, pady=7)
        self.status_badge.pack(anchor="w")

        stats = tk.Frame(sidebar, bg=COLORS["panel_soft"], highlightthickness=1, highlightbackground=COLORS["border"])
        stats.pack(fill=tk.X, padx=18, pady=10)
        tk.Label(stats, text="Workspace", font=(FONT, 11, "bold"), fg=COLORS["text"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(12, 4))
        tk.Label(stats, textvariable=self.clients_var, font=(FONT, 10), fg=COLORS["muted"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(0, 12))

        target_card = tk.Frame(sidebar, bg=COLORS["panel_soft"], highlightthickness=1, highlightbackground=COLORS["border"])
        target_card.pack(fill=tk.X, padx=18, pady=10)
        tk.Label(target_card, text="Audience", font=(FONT, 11, "bold"), fg=COLORS["text"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(12, 6))
        self.client_listbox = ttk.Combobox(target_card, textvariable=self.target_var, state="readonly", font=(FONT, 10))
        self.client_listbox.pack(fill=tk.X, padx=14, pady=(0, 14))

        actions = tk.Frame(sidebar, bg=COLORS["panel_soft"], highlightthickness=1, highlightbackground=COLORS["border"])
        actions.pack(fill=tk.X, padx=18, pady=10)
        tk.Label(actions, text="Sharing", font=(FONT, 11, "bold"), fg=COLORS["text"], bg=COLORS["panel_soft"]).pack(anchor="w", padx=14, pady=(12, 8))
        self._create_button(actions, "Send file", self.send_file, COLORS["panel_alt"]).pack(fill=tk.X, padx=14, pady=4)
        self._create_button(actions, "Send folder", self.send_folder, COLORS["panel_alt"]).pack(fill=tk.X, padx=14, pady=(4, 14))

        chat_wrap = tk.Frame(main, bg=COLORS["bg"])
        chat_wrap.grid(row=0, column=1, rowspan=2, sticky="nsew")
        chat_wrap.grid_rowconfigure(1, weight=1)
        chat_wrap.grid_columnconfigure(0, weight=1)

        chat_header = tk.Frame(chat_wrap, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["border"])
        chat_header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        tk.Label(chat_header, text="Messages", font=(FONT, 16, "bold"), fg=COLORS["text"], bg=COLORS["panel"]).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(chat_header, text="Live conversation feed", font=(FONT, 10), fg=COLORS["muted"], bg=COLORS["panel"]).pack(anchor="w", padx=16, pady=(0, 14))

        self.message_area = MessageArea(chat_wrap)
        self.message_area.grid(row=1, column=0, sticky="nsew")

        composer = tk.Frame(main, bg=COLORS["panel"], highlightthickness=1, highlightbackground=COLORS["border"])
        composer.grid(row=2, column=1, sticky="ew", pady=(14, 0))
        composer.grid_columnconfigure(0, weight=1)

        self.entry = tk.Entry(
            composer,
            font=(FONT, 12),
            fg=COLORS["input_fg"],
            bg=COLORS["input_bg"],
            relief="flat",
            bd=0,
            insertbackground=COLORS["input_fg"],
        )
        self.entry.grid(row=0, column=0, sticky="ew", padx=(16, 10), pady=16, ipady=11)
        self.entry.bind("<Return>", lambda _event: self.send_message())

        self._create_button(composer, "Send message", self.send_message, COLORS["accent"]).grid(row=0, column=1, padx=(0, 16), pady=16)

        self.update_client_list()
        self.message_area.add_message("Ready to chat.", kind="system", title="NovaTalk", timestamp=self.now())

    def _create_button(self, parent, text, command, color):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=(FONT, 10, "bold"),
            fg="white",
            bg=color,
            activeforeground="white",
            activebackground=COLORS["accent_hover"] if color == COLORS["accent"] else color,
            relief="flat",
            bd=0,
            padx=14,
            pady=10,
            cursor="hand2",
        )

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

    def set_status(self, text, level="warning"):
        self.status_var.set(text)
        color = {"success": COLORS["success"], "danger": COLORS["danger"], "warning": COLORS["warning"]}.get(level, COLORS["warning"])
        self.status_badge.configure(bg=color)

    def add_chat(self, text, kind="system", title="System"):
        self.message_area.add_message(text, kind=kind, title=title, timestamp=self.now())

    def update_client_list(self):
        def refresh():
            values = ["Everyone"]
            for client_id, (_, address, name) in sorted(self.connected_clients.items()):
                values.append(f"{client_id}: {name}")
            current = self.target_var.get()
            self.client_listbox["values"] = values
            self.target_var.set(current if current in values else values[0])
            self.clients_var.set(f"{len(self.connected_clients)} online")
        self.ui_call(refresh)

    def start_server(self):
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((HOST, PORT))
            self.server_socket.listen(10)
            self.set_status(f"Listening on {HOST}:{PORT}", "success")
            self.add_chat("Adam is online", kind="system", title="NovaTalk")
            threading.Thread(target=self.accept_connections, daemon=True).start()
        except OSError as error:
            self.set_status("Start failed", "danger")
            self.add_chat(f"Could not start the workspace: {error}", kind="system", title="Notice")

    def accept_connections(self):
        while self.running and self.server_socket:
            try:
                client_socket, client_address = self.server_socket.accept()
                client_id = self.client_counter
                self.client_counter += 1
                client_name = PERSON_NAMES[(client_id - 1) % len(PERSON_NAMES)]
                self.connected_clients[client_id] = (client_socket, client_address, client_name)
                self.update_client_list()
                client_socket.sendall(f"YOUR_PROFILE:{client_id}:{client_name}".encode())
                self.ui_call(self.add_chat, f"{client_name} joined", "system", "NovaTalk")
                threading.Thread(target=self.handle_client, args=(client_id,), daemon=True).start()
            except OSError:
                break

    def handle_client(self, client_id):
        client_data = self.connected_clients.get(client_id)
        if not client_data:
            return
        client_socket, _, client_name = client_data
        buffer = b""

        while self.running:
            try:
                data = client_socket.recv(BUFFER_SIZE)
                if not data:
                    break
                buffer += data

                while buffer:
                    if buffer.startswith(b"BROADCAST:"):
                        message = buffer[len(b"BROADCAST:"):].decode(errors="ignore").strip()
                        if message:
                            self.ui_call(self.add_chat, message, "incoming", client_name)
                            self.broadcast_message(client_id, f"{client_name}: {message}")
                        buffer = b""
                    elif buffer.startswith((b"BROADCAST_FILE:", b"BROADCAST_FOLDER:")):
                        if b"\n" not in buffer:
                            break
                        transfer_type, file_name, temp_path, buffer = self.receive_transfer(client_socket, buffer, temporary=True)
                        self.ui_call(self.add_chat, f"Shared {file_name} with everyone", "incoming", client_name)
                        outgoing_type = "FILE" if transfer_type == "BROADCAST_FILE" else "FOLDER"
                        self.broadcast_file(client_id, outgoing_type, file_name, temp_path)
                        try:
                            os.remove(temp_path)
                        except OSError:
                            pass
                    elif buffer.startswith((b"FILE:", b"FOLDER:")):
                        if b"\n" not in buffer:
                            break
                        transfer_type, file_name, save_path, buffer = self.receive_transfer(client_socket, buffer)
                        self.ui_call(self.add_chat, f"Shared {file_name}", "incoming", client_name)
                        self.handle_received_file(file_name, save_path)
                    else:
                        message = buffer.decode(errors="ignore").strip()
                        if message:
                            self.ui_call(self.add_chat, message, "incoming", client_name)
                        buffer = b""
            except OSError:
                break
            except ValueError as error:
                self.ui_call(self.add_chat, f"Unexpected data from {client_name}: {error}", "system", "Notice")
                buffer = b""

        self.remove_client(client_id)

    def receive_transfer(self, client_socket, buffer, temporary=False):
        header, rest = buffer.split(b"\n", 1)
        parts = header.decode(errors="ignore").split(":", 2)
        if len(parts) != 3:
            raise ValueError("Invalid transfer header")
        transfer_type, file_name, size_text = parts
        file_size = int(size_text)

        if temporary:
            handle = tempfile.NamedTemporaryFile(delete=False, prefix="network_transfer_", suffix=".tmp")
            save_path = handle.name
            target_file = handle
        else:
            save_path = os.path.join(BASE_DIR, f"from_{self.clean_file_name(file_name)}")
            target_file = open(save_path, "wb")

        written = 0
        overflow = b""
        with target_file:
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
        extract_dir = os.path.join(BASE_DIR, os.path.splitext(self.clean_file_name(file_name))[0])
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

    def clean_file_name(self, file_name):
        return os.path.basename(file_name).replace(" ", "_")

    def broadcast_message(self, sender_id, message):
        for client_id, (client_socket, _, client_name) in list(self.connected_clients.items()):
            if client_id == sender_id:
                continue
            try:
                client_socket.sendall(message.encode())
            except OSError:
                self.ui_call(self.add_chat, f"Could not deliver a message to {client_name}", "system", "Notice")

    def broadcast_file(self, sender_id, transfer_type, file_name, file_path):
        for client_id, (client_socket, _, client_name) in list(self.connected_clients.items()):
            if client_id == sender_id:
                continue
            try:
                self.send_file_to_socket(client_socket, transfer_type, file_path, file_name)
                self.ui_call(self.add_chat, f"Delivered {file_name} to {client_name}", "system", "Share")
            except OSError as error:
                self.ui_call(self.add_chat, f"Could not deliver {file_name} to {client_name}: {error}", "system", "Notice")

    def send_message(self):
        message = self.entry.get().strip()
        if not message:
            return
        selected_target = self.target_var.get()

        if selected_target == "Everyone":
            if not self.connected_clients:
                messagebox.showinfo("No one online", "No one is online right now.")
                return
            for _, (client_socket, _, client_name) in list(self.connected_clients.items()):
                try:
                    client_socket.sendall(message.encode())
                except OSError:
                    self.add_chat(f"Could not deliver the message to {client_name}", "system", "Notice")
            self.add_chat(message, "outgoing", "You")
        else:
            client_id = self.get_selected_client_id(selected_target)
            if client_id in self.connected_clients:
                client_socket, _, _ = self.connected_clients[client_id]
                try:
                    client_socket.sendall(message.encode())
                    self.add_chat(message, "outgoing", "You")
                except OSError as error:
                    messagebox.showerror("Send error", f"Failed to send message: {error}")

        self.entry.delete(0, tk.END)

    def send_file(self):
        file_path = filedialog.askopenfilename()
        if file_path:
            self.send_selected_payload("FILE", file_path, os.path.basename(file_path))

    def send_folder(self):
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
            self.send_selected_payload("FOLDER", temp_zip_path, f"{folder_name}.zip")
        except (OSError, zipfile.BadZipFile) as error:
            messagebox.showerror("Folder error", f"Failed to prepare folder: {error}")
        finally:
            if temp_zip_path and os.path.exists(temp_zip_path):
                os.unlink(temp_zip_path)

    def send_selected_payload(self, transfer_type, file_path, transfer_name):
        selected_target = self.target_var.get()
        if selected_target == "Everyone":
            if not self.connected_clients:
                messagebox.showinfo("No one online", "No one is online right now.")
                return
            for _, (client_socket, _, client_name) in list(self.connected_clients.items()):
                try:
                    self.send_file_to_socket(client_socket, transfer_type, file_path, transfer_name)
                except OSError as error:
                    self.add_chat(f"Could not share {transfer_name} with {client_name}: {error}", "system", "Notice")
            self.add_chat(f"Shared {transfer_name} with everyone", "outgoing", "You")
        else:
            client_id = self.get_selected_client_id(selected_target)
            if client_id in self.connected_clients:
                client_socket, _, client_name = self.connected_clients[client_id]
                try:
                    self.send_file_to_socket(client_socket, transfer_type, file_path, transfer_name)
                    self.add_chat(f"Shared {transfer_name} with {client_name}", "outgoing", "You")
                except OSError as error:
                    messagebox.showerror("Transfer error", f"Failed to send file: {error}")

    def send_file_to_socket(self, client_socket, transfer_type, file_path, transfer_name):
        file_size = os.path.getsize(file_path)
        header = f"{transfer_type}:{transfer_name}:{file_size}".encode()
        client_socket.sendall(header + b"\n")
        with open(file_path, "rb") as source_file:
            while True:
                chunk = source_file.read(BUFFER_SIZE)
                if not chunk:
                    break
                client_socket.sendall(chunk)

    def get_selected_client_id(self, selected_target):
        try:
            return int(selected_target.split(":", 1)[0].split()[1])
        except (IndexError, ValueError):
            return -1

    def remove_client(self, client_id):
        client_data = self.connected_clients.pop(client_id, None)
        if not client_data:
            return
        client_socket, _, client_name = client_data
        try:
            client_socket.close()
        except OSError:
            pass
        self.update_client_list()
        self.ui_call(self.add_chat, f"{client_name} left", "system", "NovaTalk")

    def close_app(self):
        self.running = False
        for client_id in list(self.connected_clients.keys()):
            self.remove_client(client_id)
        if self.server_socket:
            try:
                self.server_socket.close()
            except OSError:
                pass
            self.server_socket = None
        self.window.destroy()


if __name__ == "__main__":
    app = ServerApp()
    app.window.mainloop()
