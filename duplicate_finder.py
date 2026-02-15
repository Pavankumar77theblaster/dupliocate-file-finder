"""
Duplicate File Finder Pro v3.0
Modern GUI application for detecting and managing duplicate files.
Supports full PC scanning, drive selection, modern dark UI, and advanced features.
"""

import os
import sys
import json
import csv
import time
import string
import hashlib
import shutil
import ctypes
import threading
import subprocess
import winsound
from queue import Queue, Empty
from datetime import datetime
from collections import defaultdict

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ─── Constants ───

APP_NAME = "Duplicate File Finder Pro"
APP_VERSION = "3.0"
SETTINGS_FILE = os.path.join(os.path.expanduser("~"), ".dupfinder_settings.json")

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".ico", ".tiff", ".tif", ".svg"}
TEXT_EXTS = {
    ".txt", ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".hpp", ".cs",
    ".go", ".rs", ".rb", ".php", ".html", ".htm", ".css", ".xml", ".json",
    ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".log", ".md", ".rst",
    ".csv", ".sql", ".sh", ".bat", ".ps1", ".r", ".lua",
}
VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".mpg", ".mpeg"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a", ".opus"}
ARCHIVE_EXTS = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".cab", ".iso"}
DOC_EXTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf"}

SYSTEM_DIRS = {
    "Windows", "Program Files", "Program Files (x86)", "$Recycle.Bin",
    "System Volume Information", "Recovery", "PerfLogs", "ProgramData",
}
DEFAULT_EXCLUDES = {
    ".git", "__pycache__", "node_modules", ".svn", ".hg",
    "$RECYCLE.BIN", "System Volume Information",
}

HASH_ALGORITHMS = {"MD5": "md5", "SHA-1": "sha1", "SHA-256": "sha256"}

SCAN_PROFILES = {
    "Quick Scan": {"desc": "Small files only (<50MB), skip system dirs", "max_mb": 50, "skip_sys": True},
    "Standard": {"desc": "All files, skip system dirs", "max_mb": 0, "skip_sys": True},
    "Deep Scan": {"desc": "Everything including system dirs", "max_mb": 0, "skip_sys": False},
    "Images Only": {"desc": "Only image files", "max_mb": 0, "skip_sys": True, "exts": IMAGE_EXTS},
    "Videos Only": {"desc": "Only video files", "max_mb": 0, "skip_sys": True, "exts": VIDEO_EXTS},
    "Documents": {"desc": "Only document files", "max_mb": 0, "skip_sys": True, "exts": DOC_EXTS},
    "Music": {"desc": "Only audio files", "max_mb": 0, "skip_sys": True, "exts": AUDIO_EXTS},
}

# ─── Modern Theme ───

THEME = {
    "bg": "#0d1117",
    "bg2": "#161b22",
    "bg3": "#21262d",
    "card": "#1c2128",
    "card_hover": "#262c36",
    "border": "#30363d",
    "fg": "#e6edf3",
    "fg2": "#8b949e",
    "fg3": "#6e7681",
    "accent": "#58a6ff",
    "accent2": "#1f6feb",
    "accent_hover": "#79c0ff",
    "green": "#3fb950",
    "green_bg": "#1a3a2a",
    "red": "#f85149",
    "red_bg": "#3d1a1a",
    "yellow": "#d29922",
    "yellow_bg": "#3d2e00",
    "orange": "#f0883e",
    "purple": "#bc8cff",
    "cyan": "#39d2c0",
    "tree_sel": "#1f3a5f",
    "group_a": "#1a2332",
    "group_b": "#1e2a1e",
    "scrollbar": "#484f58",
}

# ─── Utility Functions ───

def format_size(size_bytes):
    if size_bytes == 0:
        return "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}" if unit != "B" else f"{int(size_bytes)} B"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def parse_size(value, unit):
    try:
        v = float(value)
    except (ValueError, TypeError):
        return 0
    return int(v * {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}.get(unit, 1))


def file_hash(filepath, algorithm="sha256", partial=False):
    h = hashlib.new(algorithm)
    try:
        with open(filepath, "rb") as f:
            if partial:
                chunk = f.read(8192)
                if chunk:
                    h.update(chunk)
            else:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
    except (PermissionError, OSError):
        return None
    return h.hexdigest()


def get_drives():
    drives = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i, letter in enumerate(string.ascii_uppercase):
        if bitmask & (1 << i):
            path = f"{letter}:\\"
            try:
                dtype = ctypes.windll.kernel32.GetDriveTypeW(path)
                # 2=Removable, 3=Fixed, 4=Network, 5=CDROM, 6=RAMDisk
                if dtype in (2, 3, 4, 6):
                    try:
                        total, used, free = shutil.disk_usage(path)
                        drives.append({
                            "path": path, "letter": letter,
                            "total": total, "used": used, "free": free,
                            "type": {2: "USB", 3: "Local", 4: "Network", 6: "RAM"}[dtype]
                        })
                    except OSError:
                        pass
            except Exception:
                pass
    return drives


def send_to_recycle_bin(filepath):
    try:
        from ctypes import windll, Structure, c_int, c_uint, c_wchar_p, byref
        class SHFILEOPSTRUCTW(Structure):
            _fields_ = [
                ("hwnd", c_int), ("wFunc", c_uint),
                ("pFrom", c_wchar_p), ("pTo", c_wchar_p),
                ("fFlags", c_uint), ("fAnyOperationsAborted", c_int),
                ("hNameMappings", c_int), ("lpszProgressTitle", c_wchar_p),
            ]
        op = SHFILEOPSTRUCTW()
        op.hwnd = 0
        op.wFunc = 3  # FO_DELETE
        op.pFrom = filepath + "\0"
        op.pTo = None
        op.fFlags = 0x40 | 0x10 | 0x04  # ALLOWUNDO | NOCONFIRM | SILENT
        return windll.shell32.SHFileOperationW(byref(op)) == 0
    except Exception:
        return False


def get_file_category(ext):
    ext = ext.lower()
    if ext in IMAGE_EXTS: return "Images"
    if ext in VIDEO_EXTS: return "Videos"
    if ext in AUDIO_EXTS: return "Music"
    if ext in DOC_EXTS: return "Documents"
    if ext in ARCHIVE_EXTS: return "Archives"
    if ext in TEXT_EXTS: return "Code/Text"
    return "Other"


def get_file_info(filepath):
    try:
        stat = os.stat(filepath)
        return {
            "size": stat.st_size,
            "created": datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
            "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "accessed": datetime.fromtimestamp(stat.st_atime).strftime("%Y-%m-%d %H:%M:%S"),
        }
    except OSError:
        return None


# ─── Scan Engine ───

class ScanEngine:
    def __init__(self, msg_queue):
        self.msg_queue = msg_queue
        self._stop = threading.Event()
        self._pause = threading.Event()
        self._pause.set()
        self._thread = None
        self.running = False

    def start(self, directories, algorithm="sha256", min_size=1, max_size=0,
              include_exts=None, exclude_exts=None, exclude_dirs=None, skip_system=True):
        self._stop.clear()
        self._pause.set()
        self.running = True
        self._thread = threading.Thread(
            target=self._run, daemon=True,
            args=(directories, algorithm, min_size, max_size,
                  include_exts, exclude_exts, exclude_dirs, skip_system),
        )
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._pause.set()
        self.running = False

    def pause(self):
        self._pause.clear()

    def resume(self):
        self._pause.set()

    @property
    def is_paused(self):
        return not self._pause.is_set()

    def _post(self, kind, **data):
        self.msg_queue.put({"kind": kind, **data})

    def _run(self, directories, algorithm, min_size, max_size,
             include_exts, exclude_exts, exclude_dirs, skip_system):
        start_time = time.time()
        self._post("status", text="Phase 1/3 — Scanning files...")
        self._post("phase", phase=1, total_phases=3)

        files_by_size = defaultdict(list)
        total_files = 0
        total_bytes = 0
        skipped = 0

        skip_dirs = set(exclude_dirs or DEFAULT_EXCLUDES)
        if skip_system:
            skip_dirs |= SYSTEM_DIRS

        for directory in directories:
            if self._stop.is_set():
                break
            for root, dirs, filenames in os.walk(directory):
                if self._stop.is_set():
                    break
                self._pause.wait()
                dirs[:] = [d for d in dirs if d not in skip_dirs]

                for name in filenames:
                    if self._stop.is_set():
                        break
                    self._pause.wait()
                    filepath = os.path.join(root, name)
                    if os.path.islink(filepath):
                        continue
                    ext = os.path.splitext(name)[1].lower()
                    if include_exts and ext not in include_exts:
                        continue
                    if exclude_exts and ext in exclude_exts:
                        continue
                    try:
                        size = os.path.getsize(filepath)
                    except OSError:
                        skipped += 1
                        continue
                    if size < min_size:
                        continue
                    if max_size > 0 and size > max_size:
                        continue
                    files_by_size[size].append(filepath)
                    total_files += 1
                    total_bytes += size
                    if total_files % 500 == 0:
                        elapsed = time.time() - start_time
                        speed = total_files / elapsed if elapsed > 0 else 0
                        self._post("progress", phase=1, scanned=total_files,
                                   total=0, current=filepath, speed=speed,
                                   bytes_scanned=total_bytes)

        if self._stop.is_set():
            self._post("cancelled")
            self.running = False
            return

        candidates = {s: p for s, p in files_by_size.items() if len(p) > 1}
        ccount = sum(len(p) for p in candidates.values())

        if ccount == 0:
            self._post("done", duplicates={}, total_files=total_files,
                       skipped=skipped, elapsed=time.time() - start_time,
                       total_bytes=total_bytes)
            self.running = False
            return

        # Phase 2: Partial hash
        self._post("status", text=f"Phase 2/3 — Partial hashing {ccount:,} candidates...")
        self._post("phase", phase=2, total_phases=3)
        partial = defaultdict(list)
        hashed = 0
        for size, paths in candidates.items():
            for path in paths:
                if self._stop.is_set():
                    break
                self._pause.wait()
                h = file_hash(path, algorithm, partial=True)
                if h:
                    partial[(size, h)].append(path)
                hashed += 1
                if hashed % 200 == 0:
                    self._post("progress", phase=2, scanned=hashed,
                               total=ccount, current=path)

        if self._stop.is_set():
            self._post("cancelled")
            self.running = False
            return

        phase3 = {k: v for k, v in partial.items() if len(v) > 1}
        p3count = sum(len(p) for p in phase3.values())

        # Phase 3: Full hash
        self._post("status", text=f"Phase 3/3 — Full hashing {p3count:,} files...")
        self._post("phase", phase=3, total_phases=3)
        full = defaultdict(list)
        hashed = 0
        for (size, _), paths in phase3.items():
            for path in paths:
                if self._stop.is_set():
                    break
                self._pause.wait()
                h = file_hash(path, algorithm, partial=False)
                if h:
                    full[(size, h)].append(path)
                hashed += 1
                if hashed % 50 == 0:
                    self._post("progress", phase=3, scanned=hashed,
                               total=p3count, current=path)

        if self._stop.is_set():
            self._post("cancelled")
            self.running = False
            return

        duplicates = {k: v for k, v in full.items() if len(v) > 1}
        self._post("done", duplicates=duplicates, total_files=total_files,
                   skipped=skipped, elapsed=time.time() - start_time,
                   total_bytes=total_bytes)
        self.running = False


# ─── Tooltip ───

class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tw = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, e=None):
        if self.tw:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tw = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self.text, bg="#e6edf3", fg="#0d1117", relief="solid",
                 borderwidth=1, font=("Segoe UI", 9), padx=8, pady=4).pack()

    def _hide(self, e=None):
        if self.tw:
            self.tw.destroy()
            self.tw = None


# ─── Settings ───

class Settings:
    DEFAULTS = {
        "hash_algorithm": "SHA-256", "min_size": 1, "min_size_unit": "B",
        "max_size": 0, "max_size_unit": "MB",
        "exclude_dirs": list(DEFAULT_EXCLUDES), "recent_dirs": [],
        "window_geometry": "1500x900", "scan_profile": "Standard",
        "sound_notify": True,
    }

    def __init__(self):
        self.data = dict(self.DEFAULTS)
        try:
            with open(SETTINGS_FILE, "r") as f:
                self.data.update(json.load(f))
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    def save(self):
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(self.data, f, indent=2)
        except OSError:
            pass

    def get(self, key, default=None):
        return self.data.get(key, default or self.DEFAULTS.get(key))

    def set(self, key, value):
        self.data[key] = value

    def add_recent(self, d):
        r = self.data.get("recent_dirs", [])
        if d in r:
            r.remove(d)
        r.insert(0, d)
        self.data["recent_dirs"] = r[:10]


# ─── Modern Button Widget ───

class ModernButton(tk.Canvas):
    def __init__(self, parent, text="", icon="", command=None, width=120, height=36,
                 bg=None, fg=None, hover_bg=None, font_size=10, **kw):
        T = THEME
        self.bg_color = bg or T["bg3"]
        self.fg_color = fg or T["fg"]
        self.hover_color = hover_bg or T["card_hover"]
        self.cmd = command
        super().__init__(parent, width=width, height=height,
                         bg=parent["bg"] if isinstance(parent, (tk.Frame, tk.LabelFrame)) else T["bg"],
                         highlightthickness=0, cursor="hand2", **kw)
        self.w = width
        self.h = height
        self.label = (icon + "  " + text).strip() if icon else text
        self.font_size = font_size
        self._draw(self.bg_color)
        self.bind("<Enter>", lambda e: self._draw(self.hover_color))
        self.bind("<Leave>", lambda e: self._draw(self.bg_color))
        self.bind("<ButtonRelease-1>", lambda e: self.cmd() if self.cmd else None)

    def _draw(self, bg):
        self.delete("all")
        r = 8
        w, h = self.w, self.h
        # Rounded rectangle
        self.create_arc(0, 0, r*2, r*2, start=90, extent=90, fill=bg, outline="")
        self.create_arc(w-r*2, 0, w, r*2, start=0, extent=90, fill=bg, outline="")
        self.create_arc(0, h-r*2, r*2, h, start=180, extent=90, fill=bg, outline="")
        self.create_arc(w-r*2, h-r*2, w, h, start=270, extent=90, fill=bg, outline="")
        self.create_rectangle(r, 0, w-r, h, fill=bg, outline="")
        self.create_rectangle(0, r, w, h-r, fill=bg, outline="")
        self.create_text(w//2, h//2, text=self.label, fill=self.fg_color,
                         font=("Segoe UI", self.font_size))


# ─── Main Application ───

class DuplicateFinderApp:
    def __init__(self, root):
        self.root = root
        self.settings = Settings()
        self.T = THEME
        self.msg_queue = Queue()
        self.engine = ScanEngine(self.msg_queue)
        self.duplicates = {}
        self.total_files = 0
        self.total_bytes = 0
        self.scan_elapsed = 0
        self.selected_items = set()
        self.group_items = {}
        self.item_paths = {}
        self.item_groups = {}
        self._preview_image = None
        self.drives = get_drives()
        self.drive_vars = {}
        self.current_view = "dashboard"

        self._setup_window()
        self._setup_styles()
        self._build_ui()
        self._bind_shortcuts()
        self._poll_queue()

    def _setup_window(self):
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry(self.settings.get("window_geometry", "1500x900"))
        self.root.minsize(1000, 650)
        self.root.configure(bg=self.T["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self):
        T = self.T
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Treeview", background=T["bg2"], foreground=T["fg"],
                     fieldbackground=T["bg2"], rowheight=28,
                     font=("Segoe UI", 9))
        s.configure("Treeview.Heading", background=T["bg3"], foreground=T["fg"],
                     font=("Segoe UI", 9, "bold"), relief="flat")
        s.map("Treeview", background=[("selected", T["tree_sel"])],
               foreground=[("selected", T["accent"])])
        s.map("Treeview.Heading", background=[("active", T["card_hover"])])
        s.configure("TProgressbar", troughcolor=T["bg3"], background=T["accent"],
                     thickness=6)
        s.configure("TNotebook", background=T["bg"], borderwidth=0)
        s.configure("TNotebook.Tab", background=T["bg3"], foreground=T["fg2"],
                     padding=[16, 6], font=("Segoe UI", 10))
        s.map("TNotebook.Tab", background=[("selected", T["bg2"])],
               foreground=[("selected", T["accent"])])
        s.configure("TCombobox", fieldbackground=T["bg3"], background=T["bg3"],
                     foreground=T["fg"])
        s.configure("Vertical.TScrollbar", background=T["bg3"],
                     troughcolor=T["bg2"], arrowcolor=T["fg3"])

    def _build_ui(self):
        T = self.T
        # ── Top Bar ──
        top = tk.Frame(self.root, bg=T["bg"], height=56)
        top.pack(fill="x")
        top.pack_propagate(False)

        # App title
        tk.Label(top, text="\u2B2A", bg=T["bg"], fg=T["accent"],
                 font=("Segoe UI", 18)).pack(side="left", padx=(16, 4))
        tk.Label(top, text=APP_NAME, bg=T["bg"], fg=T["fg"],
                 font=("Segoe UI", 14, "bold")).pack(side="left")
        tk.Label(top, text=f"v{APP_VERSION}", bg=T["bg"], fg=T["fg3"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(6, 0), pady=(6, 0))

        # Top-right controls
        rf = tk.Frame(top, bg=T["bg"])
        rf.pack(side="right", padx=16)

        tk.Label(rf, text="Hash:", bg=T["bg"], fg=T["fg2"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
        self.hash_var = tk.StringVar(value=self.settings.get("hash_algorithm", "SHA-256"))
        hcb = ttk.Combobox(rf, textvariable=self.hash_var,
                           values=list(HASH_ALGORITHMS.keys()),
                           state="readonly", width=8)
        hcb.pack(side="left", padx=(0, 16))

        ModernButton(rf, text="Shortcuts", icon="\u2328", width=110, height=30,
                     command=self._show_shortcuts, font_size=9).pack(side="left", padx=4)
        ModernButton(rf, text="About", icon="\u2139", width=80, height=30,
                     command=self._show_about, font_size=9).pack(side="left", padx=4)

        # ── Separator ──
        tk.Frame(self.root, bg=T["border"], height=1).pack(fill="x")

        # ── Main body ──
        body = tk.Frame(self.root, bg=T["bg"])
        body.pack(fill="both", expand=True)

        # Sidebar
        self._build_sidebar(body)

        # Content area
        self.content = tk.Frame(body, bg=T["bg"])
        self.content.pack(side="left", fill="both", expand=True)

        # Show dashboard first
        self._show_dashboard()

        # ── Status Bar ──
        self._build_status_bar()

    # ── Sidebar ──

    def _build_sidebar(self, parent):
        T = self.T
        sb = tk.Frame(parent, bg=T["bg2"], width=220)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)

        # Nav buttons
        nav_frame = tk.Frame(sb, bg=T["bg2"])
        nav_frame.pack(fill="x", pady=(12, 4))

        def nav_btn(text, icon, cmd):
            f = tk.Frame(nav_frame, bg=T["bg2"], cursor="hand2")
            f.pack(fill="x", padx=8, pady=2)
            lbl = tk.Label(f, text=f"  {icon}  {text}", bg=T["bg2"], fg=T["fg2"],
                           font=("Segoe UI", 10), anchor="w", padx=8, pady=8)
            lbl.pack(fill="x")
            for w in (f, lbl):
                w.bind("<Enter>", lambda e, fr=f: fr.configure(bg=T["bg3"]) or
                       [c.configure(bg=T["bg3"]) for c in fr.winfo_children()])
                w.bind("<Leave>", lambda e, fr=f: fr.configure(bg=T["bg2"]) or
                       [c.configure(bg=T["bg2"]) for c in fr.winfo_children()])
                w.bind("<Button-1>", lambda e, c=cmd: c())
            return f

        nav_btn("Dashboard", "\U0001F3E0", self._show_dashboard)
        nav_btn("Scan PC", "\U0001F4BB", self._show_scan_view)
        nav_btn("Results", "\U0001F4CB", self._show_results_view)
        nav_btn("Statistics", "\U0001F4CA", self._show_stats_view)

        # Separator
        tk.Frame(sb, bg=T["border"], height=1).pack(fill="x", padx=12, pady=8)

        # Scan profile
        pf = tk.Frame(sb, bg=T["bg2"])
        pf.pack(fill="x", padx=12)
        tk.Label(pf, text="SCAN PROFILE", bg=T["bg2"], fg=T["fg3"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.profile_var = tk.StringVar(value=self.settings.get("scan_profile", "Standard"))
        for name in SCAN_PROFILES:
            f = tk.Frame(pf, bg=T["bg2"])
            f.pack(fill="x", pady=1)
            rb = tk.Radiobutton(f, text=name, variable=self.profile_var, value=name,
                                bg=T["bg2"], fg=T["fg2"], selectcolor=T["bg3"],
                                activebackground=T["bg2"], activeforeground=T["accent"],
                                font=("Segoe UI", 9), anchor="w",
                                highlightthickness=0)
            rb.pack(fill="x")

        # Separator
        tk.Frame(sb, bg=T["border"], height=1).pack(fill="x", padx=12, pady=8)

        # Quick actions
        tk.Label(sb, text="QUICK ACTIONS", bg=T["bg2"], fg=T["fg3"],
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=12)

        af = tk.Frame(sb, bg=T["bg2"])
        af.pack(fill="x", padx=12, pady=4)

        ModernButton(af, text="Scan Entire PC", icon="\U0001F5A5",
                     width=190, height=38, command=self._scan_entire_pc,
                     bg=T["accent2"], fg="#ffffff",
                     hover_bg=T["accent"], font_size=10).pack(pady=4)
        ModernButton(af, text="Add Folder", icon="\U0001F4C1",
                     width=190, height=34, command=self._add_folder, font_size=9).pack(pady=2)
        ModernButton(af, text="Export Report", icon="\U0001F4E5",
                     width=190, height=34, command=self._export_dialog, font_size=9).pack(pady=2)

    # ── Dashboard View ──

    def _clear_content(self):
        for w in self.content.winfo_children():
            w.destroy()

    def _show_dashboard(self):
        self._clear_content()
        self.current_view = "dashboard"
        T = self.T

        # Scrollable frame
        canvas = tk.Canvas(self.content, bg=T["bg"], highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        frame = tk.Frame(canvas, bg=T["bg"])
        canvas.create_window((0, 0), window=frame, anchor="nw")
        frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))

        # Header
        hf = tk.Frame(frame, bg=T["bg"])
        hf.pack(fill="x", padx=30, pady=(24, 16))
        tk.Label(hf, text="Welcome to Duplicate File Finder Pro",
                 bg=T["bg"], fg=T["fg"], font=("Segoe UI", 20, "bold")).pack(anchor="w")
        tk.Label(hf, text="Scan your PC to find and remove duplicate files, free up disk space.",
                 bg=T["bg"], fg=T["fg2"], font=("Segoe UI", 11)).pack(anchor="w", pady=(4, 0))

        # Drive cards
        tk.Label(frame, text="YOUR DRIVES", bg=T["bg"], fg=T["fg3"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=30, pady=(10, 6))

        drives_frame = tk.Frame(frame, bg=T["bg"])
        drives_frame.pack(fill="x", padx=30)

        self.drives = get_drives()
        for drv in self.drives:
            self._create_drive_card(drives_frame, drv)

        # Quick start cards
        tk.Label(frame, text="QUICK START", bg=T["bg"], fg=T["fg3"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=30, pady=(20, 6))

        qf = tk.Frame(frame, bg=T["bg"])
        qf.pack(fill="x", padx=30)

        actions = [
            ("\U0001F5A5", "Scan Entire PC", "Scan all drives for duplicates", self._scan_entire_pc, T["accent2"]),
            ("\U0001F4C1", "Scan a Folder", "Pick a specific folder to scan", self._show_scan_view, T["green"]),
            ("\u26A1", "Quick Scan", "Fast scan, small files only", self._quick_scan, T["orange"]),
            ("\U0001F5BC", "Find Duplicate Images", "Scan for duplicate photos", lambda: self._category_scan("Images Only"), T["purple"]),
        ]

        for icon, title, desc, cmd, color in actions:
            c = tk.Frame(qf, bg=T["card"], cursor="hand2", padx=20, pady=16)
            c.pack(side="left", padx=(0, 12), pady=4)
            tk.Label(c, text=icon, bg=T["card"], fg=color,
                     font=("Segoe UI", 24)).pack(anchor="w")
            tk.Label(c, text=title, bg=T["card"], fg=T["fg"],
                     font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(6, 2))
            tk.Label(c, text=desc, bg=T["card"], fg=T["fg2"],
                     font=("Segoe UI", 9)).pack(anchor="w")
            for w in c.winfo_children():
                w.bind("<Button-1>", lambda e, fn=cmd: fn())
            c.bind("<Button-1>", lambda e, fn=cmd: fn())
            c.bind("<Enter>", lambda e, card=c: card.configure(bg=T["card_hover"]) or
                   [w.configure(bg=T["card_hover"]) for w in card.winfo_children()])
            c.bind("<Leave>", lambda e, card=c: card.configure(bg=T["card"]) or
                   [w.configure(bg=T["card"]) for w in card.winfo_children()])

        # Previous results summary
        if self.duplicates:
            tk.Label(frame, text="LAST SCAN RESULTS", bg=T["bg"], fg=T["fg3"],
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=30, pady=(20, 6))
            rf = tk.Frame(frame, bg=T["card"], padx=20, pady=16)
            rf.pack(fill="x", padx=30, pady=4)
            groups = len(self.duplicates)
            dupes = sum(len(v) - 1 for v in self.duplicates.values())
            wasted = sum(k[0] * (len(v) - 1) for k, v in self.duplicates.items())
            stats_text = (f"{groups:,} duplicate groups  |  {dupes:,} duplicate files  |  "
                          f"{format_size(wasted)} wasted space  |  "
                          f"Scanned in {self.scan_elapsed:.1f}s")
            tk.Label(rf, text=stats_text, bg=T["card"], fg=T["accent"],
                     font=("Segoe UI", 11)).pack(anchor="w")
            ModernButton(rf, text="View Results \u2192", width=140, height=32,
                         command=self._show_results_view, bg=T["accent2"],
                         fg="#ffffff", font_size=9).pack(anchor="w", pady=(8, 0))

    def _create_drive_card(self, parent, drv):
        T = self.T
        c = tk.Frame(parent, bg=T["card"], padx=16, pady=12)
        c.pack(side="left", padx=(0, 10), pady=4)

        pct = drv["used"] / drv["total"] * 100 if drv["total"] > 0 else 0
        color = T["green"] if pct < 70 else (T["yellow"] if pct < 90 else T["red"])

        tk.Label(c, text=f"\U0001F4BE  {drv['letter']}:", bg=T["card"], fg=T["fg"],
                 font=("Segoe UI", 13, "bold")).pack(anchor="w")
        tk.Label(c, text=f"{drv['type']} Drive", bg=T["card"], fg=T["fg3"],
                 font=("Segoe UI", 8)).pack(anchor="w")

        # Usage bar
        bar = tk.Canvas(c, width=160, height=8, bg=T["bg3"], highlightthickness=0)
        bar.pack(anchor="w", pady=(8, 4))
        bar.create_rectangle(0, 0, int(1.6 * pct), 8, fill=color, outline="")

        tk.Label(c, text=f"{format_size(drv['used'])} / {format_size(drv['total'])}  ({pct:.0f}%)",
                 bg=T["card"], fg=T["fg2"], font=("Segoe UI", 8)).pack(anchor="w")
        tk.Label(c, text=f"{format_size(drv['free'])} free",
                 bg=T["card"], fg=color, font=("Segoe UI", 9, "bold")).pack(anchor="w")

    # ── Scan View ──

    def _show_scan_view(self):
        self._clear_content()
        self.current_view = "scan"
        T = self.T

        frame = tk.Frame(self.content, bg=T["bg"])
        frame.pack(fill="both", expand=True, padx=30, pady=20)

        tk.Label(frame, text="Configure Scan", bg=T["bg"], fg=T["fg"],
                 font=("Segoe UI", 18, "bold")).pack(anchor="w")
        tk.Label(frame, text="Select drives and folders to scan for duplicate files.",
                 bg=T["bg"], fg=T["fg2"], font=("Segoe UI", 10)).pack(anchor="w", pady=(4, 16))

        # Drive selection
        dc = tk.LabelFrame(frame, text="  Select Drives  ", bg=T["card"], fg=T["fg"],
                           font=("Segoe UI", 10, "bold"), padx=16, pady=12,
                           bd=1, relief="flat", highlightbackground=T["border"],
                           highlightthickness=1)
        dc.pack(fill="x", pady=(0, 12))

        self.drive_vars = {}
        df = tk.Frame(dc, bg=T["card"])
        df.pack(fill="x")
        for drv in self.drives:
            var = tk.BooleanVar(value=False)
            self.drive_vars[drv["path"]] = var
            pct = drv["used"] / drv["total"] * 100 if drv["total"] > 0 else 0
            cb = tk.Checkbutton(
                df, text=f"  {drv['letter']}:  ({drv['type']}, {format_size(drv['total'])}, {pct:.0f}% used)",
                variable=var, bg=T["card"], fg=T["fg"], selectcolor=T["bg3"],
                activebackground=T["card"], activeforeground=T["accent"],
                font=("Segoe UI", 10), anchor="w", highlightthickness=0)
            cb.pack(fill="x", pady=2)

        btn_row = tk.Frame(dc, bg=T["card"])
        btn_row.pack(fill="x", pady=(8, 0))
        ModernButton(btn_row, text="Select All", width=100, height=30,
                     command=lambda: [v.set(True) for v in self.drive_vars.values()],
                     font_size=9).pack(side="left", padx=(0, 8))
        ModernButton(btn_row, text="Deselect All", width=100, height=30,
                     command=lambda: [v.set(False) for v in self.drive_vars.values()],
                     font_size=9).pack(side="left")

        # Custom folders
        fc = tk.LabelFrame(frame, text="  Additional Folders  ", bg=T["card"], fg=T["fg"],
                           font=("Segoe UI", 10, "bold"), padx=16, pady=12,
                           bd=1, relief="flat", highlightbackground=T["border"],
                           highlightthickness=1)
        fc.pack(fill="x", pady=(0, 12))

        lf = tk.Frame(fc, bg=T["card"])
        lf.pack(fill="both", expand=True)
        self.dir_listbox = tk.Listbox(lf, bg=T["bg3"], fg=T["fg"], font=("Segoe UI", 9),
                                       selectbackground=T["accent2"], selectforeground="#fff",
                                       relief="flat", height=4, highlightthickness=0,
                                       bd=0)
        self.dir_listbox.pack(fill="both", expand=True)

        bf = tk.Frame(fc, bg=T["card"])
        bf.pack(fill="x", pady=(8, 0))
        ModernButton(bf, text="+ Add Folder", width=120, height=30,
                     command=self._add_folder, font_size=9).pack(side="left", padx=(0, 8))
        ModernButton(bf, text="- Remove", width=100, height=30,
                     command=self._remove_folder, font_size=9).pack(side="left", padx=(0, 8))
        ModernButton(bf, text="Clear", width=80, height=30,
                     command=lambda: self.dir_listbox.delete(0, "end"),
                     font_size=9).pack(side="left")

        # Filters
        ftc = tk.LabelFrame(frame, text="  Filters  ", bg=T["card"], fg=T["fg"],
                            font=("Segoe UI", 10, "bold"), padx=16, pady=12,
                            bd=1, relief="flat", highlightbackground=T["border"],
                            highlightthickness=1)
        ftc.pack(fill="x", pady=(0, 12))

        fg = tk.Frame(ftc, bg=T["card"])
        fg.pack(fill="x")

        # Min size
        r1 = tk.Frame(fg, bg=T["card"])
        r1.pack(fill="x", pady=3)
        tk.Label(r1, text="Min Size:", bg=T["card"], fg=T["fg2"],
                 font=("Segoe UI", 9), width=12, anchor="w").pack(side="left")
        self.min_size_var = tk.StringVar(value="1")
        tk.Entry(r1, textvariable=self.min_size_var, width=8, bg=T["bg3"],
                 fg=T["fg"], relief="flat", font=("Segoe UI", 9),
                 insertbackground=T["fg"]).pack(side="left", padx=4)
        self.min_unit_var = tk.StringVar(value="B")
        ttk.Combobox(r1, textvariable=self.min_unit_var, values=["B","KB","MB","GB"],
                     state="readonly", width=4).pack(side="left", padx=4)

        # Max size
        r2 = tk.Frame(fg, bg=T["card"])
        r2.pack(fill="x", pady=3)
        tk.Label(r2, text="Max Size:", bg=T["card"], fg=T["fg2"],
                 font=("Segoe UI", 9), width=12, anchor="w").pack(side="left")
        self.max_size_var = tk.StringVar(value="0")
        tk.Entry(r2, textvariable=self.max_size_var, width=8, bg=T["bg3"],
                 fg=T["fg"], relief="flat", font=("Segoe UI", 9),
                 insertbackground=T["fg"]).pack(side="left", padx=4)
        self.max_unit_var = tk.StringVar(value="MB")
        ttk.Combobox(r2, textvariable=self.max_unit_var, values=["B","KB","MB","GB"],
                     state="readonly", width=4).pack(side="left", padx=4)
        tk.Label(r2, text="(0 = no limit)", bg=T["card"], fg=T["fg3"],
                 font=("Segoe UI", 8)).pack(side="left", padx=8)

        # Include extensions
        r3 = tk.Frame(fg, bg=T["card"])
        r3.pack(fill="x", pady=3)
        tk.Label(r3, text="Include Ext:", bg=T["card"], fg=T["fg2"],
                 font=("Segoe UI", 9), width=12, anchor="w").pack(side="left")
        self.include_ext_var = tk.StringVar(value="")
        e3 = tk.Entry(r3, textvariable=self.include_ext_var, width=30, bg=T["bg3"],
                      fg=T["fg"], relief="flat", font=("Segoe UI", 9),
                      insertbackground=T["fg"])
        e3.pack(side="left", padx=4)
        ToolTip(e3, "e.g. .jpg .png .mp4  (blank = all)")

        # Exclude extensions
        r4 = tk.Frame(fg, bg=T["card"])
        r4.pack(fill="x", pady=3)
        tk.Label(r4, text="Exclude Ext:", bg=T["card"], fg=T["fg2"],
                 font=("Segoe UI", 9), width=12, anchor="w").pack(side="left")
        self.exclude_ext_var = tk.StringVar(value="")
        tk.Entry(r4, textvariable=self.exclude_ext_var, width=30, bg=T["bg3"],
                 fg=T["fg"], relief="flat", font=("Segoe UI", 9),
                 insertbackground=T["fg"]).pack(side="left", padx=4)

        # Start button
        btn_f = tk.Frame(frame, bg=T["bg"])
        btn_f.pack(fill="x", pady=12)
        ModernButton(btn_f, text="\u25B6  Start Scan", width=180, height=44,
                     command=self._start_scan, bg=T["accent2"], fg="#ffffff",
                     hover_bg=T["accent"], font_size=12).pack(side="left", padx=(0, 12))
        ModernButton(btn_f, text="\u23F8  Pause", width=100, height=40,
                     command=self._toggle_pause, font_size=10).pack(side="left", padx=(0, 8))
        ModernButton(btn_f, text="\u23F9  Stop", width=100, height=40,
                     command=self._stop_scan, font_size=10).pack(side="left")

        # Progress area
        self.scan_progress_frame = tk.Frame(frame, bg=T["card"], padx=16, pady=12)
        self.scan_progress_frame.pack(fill="x", pady=(8, 0))

        self.phase_label = tk.Label(self.scan_progress_frame, text="Ready to scan",
                                     bg=T["card"], fg=T["accent"],
                                     font=("Segoe UI", 11, "bold"))
        self.phase_label.pack(anchor="w")
        self.scan_detail_label = tk.Label(self.scan_progress_frame, text="",
                                           bg=T["card"], fg=T["fg2"],
                                           font=("Segoe UI", 9))
        self.scan_detail_label.pack(anchor="w", pady=(2, 6))
        self.scan_progress = ttk.Progressbar(self.scan_progress_frame, mode="determinate",
                                              length=500)
        self.scan_progress.pack(fill="x")

    # ── Results View ──

    def _show_results_view(self):
        self._clear_content()
        self.current_view = "results"
        T = self.T

        frame = tk.Frame(self.content, bg=T["bg"])
        frame.pack(fill="both", expand=True)

        # Top bar with stats and actions
        top = tk.Frame(frame, bg=T["bg"])
        top.pack(fill="x", padx=20, pady=(16, 8))

        if self.duplicates:
            groups = len(self.duplicates)
            dupes = sum(len(v) - 1 for v in self.duplicates.values())
            wasted = sum(k[0] * (len(v) - 1) for k, v in self.duplicates.items())
        else:
            groups = dupes = 0
            wasted = 0

        # Stat pills
        sf = tk.Frame(top, bg=T["bg"])
        sf.pack(side="left")

        for label, val, color in [("Groups", str(groups), T["accent"]),
                                   ("Duplicates", str(dupes), T["orange"]),
                                   ("Wasted", format_size(wasted), T["red"]),
                                   ("Selected", "0", T["green"])]:
            pill = tk.Frame(sf, bg=T["card"], padx=12, pady=6)
            pill.pack(side="left", padx=(0, 8))
            tk.Label(pill, text=label, bg=T["card"], fg=T["fg3"],
                     font=("Segoe UI", 8)).pack(side="left", padx=(0, 6))
            lbl = tk.Label(pill, text=val, bg=T["card"], fg=color,
                           font=("Segoe UI", 10, "bold"))
            lbl.pack(side="left")
            if label == "Selected":
                self._sel_count_label = lbl

        # Action buttons
        af = tk.Frame(top, bg=T["bg"])
        af.pack(side="right")

        ModernButton(af, text="Recycle", icon="\U0001F5D1", width=100, height=30,
                     command=self._delete_recycle, bg=T["red_bg"], fg=T["red"],
                     hover_bg="#4a2020", font_size=9).pack(side="left", padx=4)
        ModernButton(af, text="Move", icon="\U0001F4E6", width=90, height=30,
                     command=self._move_selected, font_size=9).pack(side="left", padx=4)
        ModernButton(af, text="Export", icon="\U0001F4E5", width=90, height=30,
                     command=self._export_dialog, font_size=9).pack(side="left", padx=4)

        # Search + selection bar
        ctrl = tk.Frame(frame, bg=T["bg"])
        ctrl.pack(fill="x", padx=20, pady=(0, 6))

        # Search
        tk.Label(ctrl, text="\U0001F50D", bg=T["bg"], font=("Segoe UI", 10)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._filter_results())
        se = tk.Entry(ctrl, textvariable=self.search_var, bg=T["bg3"], fg=T["fg"],
                      relief="flat", font=("Segoe UI", 10), width=30,
                      insertbackground=T["fg"])
        se.pack(side="left", padx=6)

        # Quick select buttons
        for text, cmd in [("Keep Newest", lambda: self._auto_select("newest")),
                          ("Keep Oldest", lambda: self._auto_select("oldest")),
                          ("Keep Shortest", lambda: self._auto_select("shortest")),
                          ("Select All", self._select_all),
                          ("Deselect", self._deselect_all),
                          ("Invert", self._invert_selection)]:
            b = tk.Label(ctrl, text=text, bg=T["bg3"], fg=T["fg2"],
                         font=("Segoe UI", 8), padx=8, pady=3, cursor="hand2")
            b.pack(side="left", padx=2)
            b.bind("<Button-1>", lambda e, c=cmd: c())
            b.bind("<Enter>", lambda e, w=b: w.configure(bg=T["card_hover"], fg=T["accent"]))
            b.bind("<Leave>", lambda e, w=b: w.configure(bg=T["bg3"], fg=T["fg2"]))

        # Main paned: tree + preview
        pw = tk.PanedWindow(frame, orient="horizontal", bg=T["border"],
                            sashwidth=4, sashrelief="flat")
        pw.pack(fill="both", expand=True, padx=20, pady=(0, 8))

        # Tree
        tf = tk.Frame(pw, bg=T["bg2"])
        pw.add(tf, minsize=500)

        columns = ("marked", "filename", "size", "modified", "directory", "category")
        self.tree = ttk.Treeview(tf, columns=columns, show="tree headings",
                                  selectmode="extended")
        self.tree.heading("#0", text="", anchor="w")
        self.tree.column("#0", width=30, stretch=False)
        self.tree.heading("marked", text="\u2611", anchor="center")
        self.tree.column("marked", width=32, stretch=False, anchor="center")
        self.tree.heading("filename", text="Filename",
                          command=lambda: self._sort_column("filename"))
        self.tree.column("filename", width=220, anchor="w")
        self.tree.heading("size", text="Size",
                          command=lambda: self._sort_column("size"))
        self.tree.column("size", width=80, anchor="e")
        self.tree.heading("modified", text="Modified",
                          command=lambda: self._sort_column("modified"))
        self.tree.column("modified", width=130, anchor="w")
        self.tree.heading("directory", text="Directory",
                          command=lambda: self._sort_column("directory"))
        self.tree.column("directory", width=280, anchor="w")
        self.tree.heading("category", text="Type")
        self.tree.column("category", width=80, anchor="center")

        self.tree.tag_configure("group_a", background=T["group_a"])
        self.tree.tag_configure("group_b", background=T["group_b"])
        self.tree.tag_configure("marked", background=T["red_bg"])
        self.tree.tag_configure("group_header", font=("Segoe UI", 9, "bold"))

        vsb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tf, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tf.grid_rowconfigure(0, weight=1)
        tf.grid_columnconfigure(0, weight=1)

        self.tree.bind("<ButtonRelease-1>", self._on_tree_click)
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Button-3>", self._show_context_menu)
        self.tree.bind("<Double-1>", self._open_file)

        # Context menu
        self.ctx_menu = tk.Menu(self.root, tearoff=0, bg=T["card"], fg=T["fg"],
                                activebackground=T["accent2"], activeforeground="#fff",
                                font=("Segoe UI", 9))
        self.ctx_menu.add_command(label="\u25B6  Open File", command=self._open_file)
        self.ctx_menu.add_command(label="\U0001F4C2  Open Folder", command=self._open_folder)
        self.ctx_menu.add_command(label="\U0001F4CB  Copy Path", command=self._copy_path)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="\u2611  Mark for Deletion", command=self._mark_selected)
        self.ctx_menu.add_command(label="\u2610  Unmark", command=self._unmark_selected)
        self.ctx_menu.add_command(label="\u2611  Mark Group", command=self._mark_group)
        self.ctx_menu.add_command(label="\u2610  Unmark Group", command=self._unmark_group)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="\U0001F5D1  Delete (Recycle)", command=self._delete_recycle)
        self.ctx_menu.add_command(label="\u2716  Delete (Permanent)", command=self._delete_permanent)
        self.ctx_menu.add_separator()
        self.ctx_menu.add_command(label="\u2139  Properties", command=self._show_properties)

        # Preview panel
        pf = tk.Frame(pw, bg=T["bg2"])
        pw.add(pf, minsize=250, width=300)

        self.preview_label = tk.Label(pf, text="Select a file\nto preview",
                                       bg=T["bg2"], fg=T["fg3"],
                                       font=("Segoe UI", 10))
        self.preview_label.pack(fill="both", expand=True)
        self.preview_canvas = tk.Canvas(pf, bg=T["bg2"], highlightthickness=0)
        self.preview_text = tk.Text(pf, bg=T["bg3"], fg=T["fg"], font=("Consolas", 9),
                                     wrap="word", state="disabled", relief="flat",
                                     highlightthickness=0, insertbackground=T["fg"])
        self.info_text = tk.Text(pf, bg=T["bg2"], fg=T["fg"], font=("Segoe UI", 9),
                                  wrap="word", state="disabled", relief="flat",
                                  highlightthickness=0, padx=10, pady=10)

        # Populate tree
        self._populate_tree()

    # ── Statistics View ──

    def _show_stats_view(self):
        self._clear_content()
        self.current_view = "stats"
        T = self.T

        frame = tk.Frame(self.content, bg=T["bg"])
        frame.pack(fill="both", expand=True, padx=30, pady=20)

        tk.Label(frame, text="Scan Statistics", bg=T["bg"], fg=T["fg"],
                 font=("Segoe UI", 18, "bold")).pack(anchor="w")

        if not self.duplicates:
            tk.Label(frame, text="No scan data yet. Run a scan first.",
                     bg=T["bg"], fg=T["fg2"], font=("Segoe UI", 12)).pack(anchor="w", pady=20)
            return

        groups = len(self.duplicates)
        dupes = sum(len(v) - 1 for v in self.duplicates.values())
        wasted = sum(k[0] * (len(v) - 1) for k, v in self.duplicates.items())

        # Summary cards
        cf = tk.Frame(frame, bg=T["bg"])
        cf.pack(fill="x", pady=16)

        for title, val, color in [
            ("Files Scanned", f"{self.total_files:,}", T["accent"]),
            ("Duplicate Groups", f"{groups:,}", T["orange"]),
            ("Duplicate Files", f"{dupes:,}", T["red"]),
            ("Wasted Space", format_size(wasted), T["red"]),
            ("Scan Time", f"{self.scan_elapsed:.1f}s", T["green"]),
            ("Data Scanned", format_size(self.total_bytes), T["purple"]),
        ]:
            card = tk.Frame(cf, bg=T["card"], padx=20, pady=14)
            card.pack(side="left", padx=(0, 10))
            tk.Label(card, text=title, bg=T["card"], fg=T["fg3"],
                     font=("Segoe UI", 9)).pack(anchor="w")
            tk.Label(card, text=val, bg=T["card"], fg=color,
                     font=("Segoe UI", 16, "bold")).pack(anchor="w")

        # Category breakdown
        ext_counts = defaultdict(lambda: {"count": 0, "size": 0})
        for (size, _), paths in self.duplicates.items():
            for p in paths[1:]:
                cat = get_file_category(os.path.splitext(p)[1])
                ext_counts[cat]["count"] += 1
                ext_counts[cat]["size"] += size

        if ext_counts:
            tk.Label(frame, text="DUPLICATES BY CATEGORY", bg=T["bg"], fg=T["fg3"],
                     font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(10, 6))

            canvas = tk.Canvas(frame, bg=T["card"], height=200, highlightthickness=0)
            canvas.pack(fill="x")
            canvas.update_idletasks()

            colors = [T["accent"], T["green"], T["orange"], T["red"],
                      T["purple"], T["cyan"], T["yellow"]]
            sorted_cats = sorted(ext_counts.items(), key=lambda x: x[1]["size"], reverse=True)
            total_wasted = max(sum(v["size"] for v in ext_counts.values()), 1)

            y = 16
            for i, (cat, info) in enumerate(sorted_cats):
                pct = info["size"] / total_wasted
                color = colors[i % len(colors)]
                bw = max(int(pct * 500), 8)
                canvas.create_rectangle(16, y, 16 + bw, y + 22, fill=color, outline="")
                canvas.create_text(bw + 28, y + 11,
                                   text=f"{cat}: {info['count']} files, {format_size(info['size'])} ({pct*100:.1f}%)",
                                   anchor="w", fill=T["fg"], font=("Segoe UI", 9))
                y += 30

    # ── Status Bar ──

    def _build_status_bar(self):
        T = self.T
        sb = tk.Frame(self.root, bg=T["bg2"], height=32)
        sb.pack(fill="x", side="bottom")
        sb.pack_propagate(False)

        tk.Frame(self.root, bg=T["border"], height=1).pack(fill="x", side="bottom")

        self.status_var = tk.StringVar(value="Ready")
        tk.Label(sb, textvariable=self.status_var, bg=T["bg2"], fg=T["fg2"],
                 font=("Segoe UI", 9), padx=12).pack(side="left")

        self.progress = ttk.Progressbar(sb, mode="determinate", length=200)
        self.progress.pack(side="right", padx=12, pady=8)

        self.file_count_var = tk.StringVar(value="")
        tk.Label(sb, textvariable=self.file_count_var, bg=T["bg2"], fg=T["fg3"],
                 font=("Segoe UI", 9), padx=8).pack(side="right")

    # ── Keyboard Shortcuts ──

    def _bind_shortcuts(self):
        self.root.bind("<Control-o>", lambda e: self._add_folder())
        self.root.bind("<Control-s>", lambda e: self._start_scan())
        self.root.bind("<Control-e>", lambda e: self._export_dialog())
        self.root.bind("<Control-a>", lambda e: self._select_all())
        self.root.bind("<Escape>", lambda e: self._stop_scan())
        self.root.bind("<F5>", lambda e: self._show_results_view())
        self.root.bind("<Delete>", lambda e: self._delete_recycle())

    # ── Queue Polling ──

    def _poll_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                kind = msg["kind"]
                if kind == "status":
                    self.status_var.set(msg["text"])
                    if self.current_view == "scan":
                        try:
                            self.phase_label.config(text=msg["text"])
                        except (tk.TclError, AttributeError):
                            pass
                elif kind == "progress":
                    scanned = msg.get("scanned", 0)
                    total = msg.get("total", 0)
                    current = msg.get("current", "")
                    if total > 0:
                        self.progress["value"] = (scanned / total) * 100
                        if self.current_view == "scan":
                            try:
                                self.scan_progress["value"] = (scanned / total) * 100
                            except (tk.TclError, AttributeError):
                                pass
                    fname = os.path.basename(current)[:50]
                    speed = msg.get("speed", 0)
                    bscanned = msg.get("bytes_scanned", 0)
                    detail = f"{scanned:,}" + (f"/{total:,}" if total else "") + " files"
                    if speed > 0:
                        detail += f"  |  {speed:.0f} files/sec"
                    if bscanned > 0:
                        detail += f"  |  {format_size(bscanned)}"
                    self.file_count_var.set(detail)
                    if self.current_view == "scan":
                        try:
                            self.scan_detail_label.config(text=f"{fname}  — {detail}")
                        except (tk.TclError, AttributeError):
                            pass
                elif kind == "done":
                    self.duplicates = msg.get("duplicates", {})
                    self.total_files = msg.get("total_files", 0)
                    self.total_bytes = msg.get("total_bytes", 0)
                    self.scan_elapsed = msg.get("elapsed", 0)
                    self.progress["value"] = 100
                    groups = len(self.duplicates)
                    dupes = sum(len(v) - 1 for v in self.duplicates.values())
                    wasted = sum(k[0] * (len(v) - 1) for k, v in self.duplicates.items())
                    self.status_var.set(
                        f"Done in {self.scan_elapsed:.1f}s — {self.total_files:,} files, "
                        f"{groups} groups, {dupes} dupes, {format_size(wasted)} wasted")
                    if self.current_view == "scan":
                        try:
                            self.phase_label.config(text=f"Scan complete! Found {groups} duplicate groups.")
                            self.scan_detail_label.config(text=f"{dupes} duplicate files, {format_size(wasted)} wasted")
                            self.scan_progress["value"] = 100
                        except (tk.TclError, AttributeError):
                            pass
                    if self.settings.get("sound_notify", True):
                        try:
                            winsound.MessageBeep()
                        except Exception:
                            pass
                    self._show_results_view()
                elif kind == "cancelled":
                    self.status_var.set("Scan cancelled.")
                    self.progress["value"] = 0
        except Empty:
            pass
        self.root.after(80, self._poll_queue)

    # ── Scan Actions ──

    def _get_scan_dirs(self):
        dirs = []
        if hasattr(self, "drive_vars"):
            for path, var in self.drive_vars.items():
                if var.get():
                    dirs.append(path)
        if hasattr(self, "dir_listbox"):
            dirs.extend(self.dir_listbox.get(0, "end"))
        return dirs

    def _start_scan(self):
        dirs = self._get_scan_dirs()
        if not dirs:
            messagebox.showwarning("No Targets", "Select drives or add folders to scan.")
            return
        profile = SCAN_PROFILES.get(self.profile_var.get(), {})
        algo = HASH_ALGORITHMS.get(self.hash_var.get(), "sha256")
        min_size = parse_size(self.min_size_var.get(), self.min_unit_var.get())
        max_size = parse_size(self.max_size_var.get(), self.max_unit_var.get())
        if profile.get("max_mb"):
            max_size = profile["max_mb"] * 1024 * 1024

        include_exts = profile.get("exts")
        if not include_exts:
            inc = self.include_ext_var.get().strip()
            if inc:
                include_exts = {(e if e.startswith(".") else "." + e).lower() for e in inc.split()}
        exclude_exts = None
        exc = self.exclude_ext_var.get().strip()
        if exc:
            exclude_exts = {(e if e.startswith(".") else "." + e).lower() for e in exc.split()}

        skip_system = profile.get("skip_sys", True)

        self.selected_items.clear()
        self.group_items.clear()
        self.item_paths.clear()
        self.item_groups.clear()
        self.progress["value"] = 0
        self.status_var.set("Starting scan...")

        self.engine.start(dirs, algo, min_size, max_size,
                          include_exts, exclude_exts, None, skip_system)

    def _scan_entire_pc(self):
        self._show_scan_view()
        self.root.after(100, lambda: [v.set(True) for v in self.drive_vars.values()])
        self.root.after(200, self._start_scan)

    def _quick_scan(self):
        self.profile_var.set("Quick Scan")
        self._show_scan_view()
        self.root.after(100, lambda: [v.set(True) for v in self.drive_vars.values()])
        self.root.after(200, self._start_scan)

    def _category_scan(self, profile_name):
        self.profile_var.set(profile_name)
        self._show_scan_view()
        self.root.after(100, lambda: [v.set(True) for v in self.drive_vars.values()])
        self.root.after(200, self._start_scan)

    def _toggle_pause(self):
        if self.engine.is_paused:
            self.engine.resume()
            self.status_var.set("Resumed.")
        else:
            self.engine.pause()
            self.status_var.set("Paused.")

    def _stop_scan(self):
        self.engine.stop()

    def _add_folder(self):
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            if hasattr(self, "dir_listbox"):
                items = list(self.dir_listbox.get(0, "end"))
                if folder not in items:
                    self.dir_listbox.insert("end", folder)
            self.settings.add_recent(folder)

    def _remove_folder(self):
        if hasattr(self, "dir_listbox"):
            sel = self.dir_listbox.curselection()
            if sel:
                self.dir_listbox.delete(sel[0])

    # ── Tree Operations ──

    def _populate_tree(self):
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.selected_items.clear()
        self.group_items.clear()
        self.item_paths.clear()
        self.item_groups.clear()

        if not self.duplicates:
            return

        T = self.T
        sorted_groups = sorted(self.duplicates.items(),
                                key=lambda x: x[0][0] * len(x[1]), reverse=True)

        for idx, ((size, hash_val), paths) in enumerate(sorted_groups):
            tag = "group_a" if idx % 2 == 0 else "group_b"
            gid = self.tree.insert(
                "", "end", text="\u25BC",
                values=("", f"Group {idx+1} ({len(paths)} files)",
                        format_size(size), "", "", ""),
                tags=("group_header", tag), open=True)
            children = []
            for path in paths:
                fname = os.path.basename(path)
                dirn = os.path.dirname(path)
                ext = os.path.splitext(path)[1].lower()
                cat = get_file_category(ext)
                try:
                    mtime = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
                except OSError:
                    mtime = "?"
                cid = self.tree.insert(
                    gid, "end", text="",
                    values=("\u2610", fname, format_size(size), mtime, dirn, cat),
                    tags=(tag,))
                self.item_paths[cid] = path
                self.item_groups[cid] = gid
                children.append(cid)
            self.group_items[gid] = children

    def _filter_results(self):
        if not hasattr(self, "tree"):
            return
        q = self.search_var.get().lower().strip()
        if not q:
            for gid in self.group_items:
                try: self.tree.reattach(gid, "", "end")
                except tk.TclError: pass
                for cid in self.group_items[gid]:
                    try: self.tree.reattach(cid, gid, "end")
                    except tk.TclError: pass
            return
        for gid, children in self.group_items.items():
            vis = []
            for cid in children:
                if q in self.item_paths.get(cid, "").lower():
                    vis.append(cid)
                    try: self.tree.reattach(cid, gid, "end")
                    except tk.TclError: pass
                else:
                    try: self.tree.detach(cid)
                    except tk.TclError: pass
            if vis:
                try: self.tree.reattach(gid, "", "end")
                except tk.TclError: pass
            else:
                try: self.tree.detach(gid)
                except tk.TclError: pass

    def _on_tree_click(self, event):
        col = self.tree.identify_column(event.x)
        item = self.tree.identify_row(event.y)
        if item and item not in self.group_items and col == "#1":
            self._toggle_mark(item)

    def _on_tree_select(self, event):
        sel = self.tree.selection()
        if sel:
            path = self.item_paths.get(sel[0])
            if path:
                self._show_preview(path)

    def _toggle_mark(self, item):
        T = self.T
        if item in self.selected_items:
            self.selected_items.discard(item)
            gid = self.item_groups.get(item)
            tag = "group_a" if gid and list(self.group_items.keys()).index(gid) % 2 == 0 else "group_b"
            self.tree.item(item, values=("\u2610",) + self.tree.item(item, "values")[1:])
            self.tree.item(item, tags=(tag,))
        else:
            self.selected_items.add(item)
            self.tree.item(item, values=("\u2611",) + self.tree.item(item, "values")[1:])
            self.tree.item(item, tags=("marked",))
        self._update_sel_count()

    def _update_sel_count(self):
        count = len(self.selected_items)
        total = sum(os.path.getsize(self.item_paths[i])
                    for i in self.selected_items
                    if i in self.item_paths and os.path.exists(self.item_paths[i]))
        self.file_count_var.set(f"{count} selected ({format_size(total)})")
        if hasattr(self, "_sel_count_label"):
            try:
                self._sel_count_label.config(text=str(count))
            except tk.TclError:
                pass

    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.ctx_menu.post(event.x_root, event.y_root)

    # ── Selection Strategies ──

    def _select_all(self):
        for children in self.group_items.values():
            for c in children[1:]:
                if c not in self.selected_items:
                    self._toggle_mark(c)

    def _deselect_all(self):
        for item in list(self.selected_items):
            self._toggle_mark(item)

    def _invert_selection(self):
        all_items = {c for ch in self.group_items.values() for c in ch}
        for item in all_items:
            self._toggle_mark(item)

    def _auto_select(self, strategy):
        self._deselect_all()
        keep_folder = None
        if strategy == "folder":
            keep_folder = filedialog.askdirectory(title="Keep files in this folder")
            if not keep_folder:
                return
        for children in self.group_items.values():
            if not children:
                continue
            paths = [(c, self.item_paths.get(c, "")) for c in children]
            if strategy == "newest":
                keep = max(paths, key=lambda x: os.path.getmtime(x[1]) if os.path.exists(x[1]) else 0)
            elif strategy == "oldest":
                keep = min(paths, key=lambda x: os.path.getmtime(x[1]) if os.path.exists(x[1]) else float("inf"))
            elif strategy == "shortest":
                keep = min(paths, key=lambda x: len(x[1]))
            elif strategy == "folder" and keep_folder:
                inf = [p for p in paths if p[1].startswith(keep_folder)]
                keep = inf[0] if inf else paths[0]
            else:
                keep = paths[0]
            for cid, _ in paths:
                if cid != keep[0] and cid not in self.selected_items:
                    self._toggle_mark(cid)

    def _mark_selected(self):
        for item in self.tree.selection():
            if item in self.item_paths and item not in self.selected_items:
                self._toggle_mark(item)

    def _unmark_selected(self):
        for item in self.tree.selection():
            if item in self.selected_items:
                self._toggle_mark(item)

    def _mark_group(self):
        sel = self.tree.selection()
        if sel:
            g = self.item_groups.get(sel[0], sel[0])
            for c in self.group_items.get(g, [])[1:]:
                if c not in self.selected_items:
                    self._toggle_mark(c)

    def _unmark_group(self):
        sel = self.tree.selection()
        if sel:
            g = self.item_groups.get(sel[0], sel[0])
            for c in self.group_items.get(g, []):
                if c in self.selected_items:
                    self._toggle_mark(c)

    def _sort_column(self, col):
        for gid, children in self.group_items.items():
            data = [(c, self.tree.item(c, "values"), self.item_paths.get(c, "")) for c in children]
            ci = {"filename": 1, "size": 2, "modified": 3, "directory": 4}.get(col, 1)
            if col == "size":
                data.sort(key=lambda x: os.path.getsize(x[2]) if os.path.exists(x[2]) else 0, reverse=True)
            else:
                data.sort(key=lambda x: x[1][ci].lower() if ci < len(x[1]) else "")
            for i, (cid, _, _) in enumerate(data):
                self.tree.move(cid, gid, i)

    # ── File Actions ──

    def _open_file(self, event=None):
        sel = self.tree.selection()
        if sel:
            path = self.item_paths.get(sel[0])
            if path and os.path.exists(path):
                os.startfile(path)

    def _open_folder(self):
        sel = self.tree.selection()
        if sel:
            path = self.item_paths.get(sel[0])
            if path and os.path.exists(path):
                subprocess.Popen(f'explorer /select,"{path}"')

    def _copy_path(self):
        sel = self.tree.selection()
        if sel:
            path = self.item_paths.get(sel[0])
            if path:
                self.root.clipboard_clear()
                self.root.clipboard_append(path)
                self.status_var.set(f"Copied: {path}")

    def _delete_recycle(self):
        if not self.selected_items:
            messagebox.showinfo("None Selected", "Mark files first.")
            return
        count = len(self.selected_items)
        total = sum(os.path.getsize(self.item_paths[i]) for i in self.selected_items
                    if i in self.item_paths and os.path.exists(self.item_paths[i]))
        if not messagebox.askyesno("Confirm", f"Move {count} files ({format_size(total)}) to Recycle Bin?"):
            return
        deleted = 0
        for item in list(self.selected_items):
            path = self.item_paths.get(item)
            if path and os.path.exists(path) and send_to_recycle_bin(path):
                deleted += 1
                self._remove_item(item)
        self.status_var.set(f"Recycled {deleted} files.")

    def _delete_permanent(self):
        if not self.selected_items:
            return
        count = len(self.selected_items)
        if not messagebox.askyesno("PERMANENT", f"Permanently delete {count} files?\nCANNOT be undone!", icon="warning"):
            return
        deleted = 0
        for item in list(self.selected_items):
            path = self.item_paths.get(item)
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                    deleted += 1
                    self._remove_item(item)
                except OSError:
                    pass
        self.status_var.set(f"Deleted {deleted} files permanently.")

    def _move_selected(self):
        if not self.selected_items:
            return
        dest = filedialog.askdirectory(title="Move to...")
        if not dest:
            return
        moved = 0
        for item in list(self.selected_items):
            path = self.item_paths.get(item)
            if path and os.path.exists(path):
                try:
                    shutil.move(path, os.path.join(dest, os.path.basename(path)))
                    moved += 1
                    self._remove_item(item)
                except OSError:
                    pass
        self.status_var.set(f"Moved {moved} files.")

    def _remove_item(self, item):
        self.selected_items.discard(item)
        g = self.item_groups.get(item)
        if g and g in self.group_items:
            self.group_items[g] = [c for c in self.group_items[g] if c != item]
            if len(self.group_items[g]) <= 1:
                try: self.tree.delete(g)
                except tk.TclError: pass
                del self.group_items[g]
            else:
                try: self.tree.delete(item)
                except tk.TclError: pass
        self.item_paths.pop(item, None)
        self.item_groups.pop(item, None)
        self._update_sel_count()

    def _show_properties(self):
        sel = self.tree.selection()
        if not sel:
            return
        path = self.item_paths.get(sel[0])
        if not path:
            return
        info = get_file_info(path)
        if not info:
            return
        T = self.T
        win = tk.Toplevel(self.root)
        win.title("Properties")
        win.geometry("480x340")
        win.configure(bg=T["bg"])
        props = [
            ("File", os.path.basename(path)), ("Path", path),
            ("Size", f"{format_size(info['size'])}  ({info['size']:,} bytes)"),
            ("Category", get_file_category(os.path.splitext(path)[1])),
            ("Created", info["created"]), ("Modified", info["modified"]),
            ("Accessed", info["accessed"]),
            ("Hash", file_hash(path, HASH_ALGORITHMS.get(self.hash_var.get(), "sha256")) or "N/A"),
        ]
        for i, (k, v) in enumerate(props):
            tk.Label(win, text=k+":", bg=T["bg"], fg=T["fg3"], font=("Segoe UI", 9, "bold"),
                     anchor="w").grid(row=i, column=0, sticky="nw", padx=(16, 8), pady=3)
            tk.Label(win, text=str(v), bg=T["bg"], fg=T["fg"], font=("Segoe UI", 9),
                     anchor="w", wraplength=320, justify="left").grid(
                row=i, column=1, sticky="nw", padx=(0, 16), pady=3)

    # ── Preview ──

    def _show_preview(self, path):
        if not hasattr(self, "preview_label"):
            return
        T = self.T
        self.preview_label.pack_forget()
        self.preview_canvas.pack_forget()
        self.preview_text.pack_forget()
        if hasattr(self, "info_text"):
            self.info_text.pack_forget()
        self._preview_image = None

        ext = os.path.splitext(path)[1].lower()

        if HAS_PIL and ext in IMAGE_EXTS:
            try:
                img = Image.open(path)
                img.thumbnail((280, 320), Image.Resampling.LANCZOS)
                self._preview_image = ImageTk.PhotoImage(img)
                self.preview_canvas.pack(fill="both", expand=True)
                self.preview_canvas.delete("all")
                self.preview_canvas.update_idletasks()
                cw = max(self.preview_canvas.winfo_width(), 100)
                ch = max(self.preview_canvas.winfo_height(), 100)
                self.preview_canvas.create_image(cw//2, ch//2, image=self._preview_image, anchor="center")
            except Exception:
                self.preview_label.config(text="Cannot preview")
                self.preview_label.pack(fill="both", expand=True)
        elif ext in TEXT_EXTS:
            try:
                with open(path, "r", errors="replace") as f:
                    content = "".join(f.readlines()[:80])
                self.preview_text.pack(fill="both", expand=True)
                self.preview_text.config(state="normal")
                self.preview_text.delete("1.0", "end")
                self.preview_text.insert("1.0", content)
                self.preview_text.config(state="disabled")
            except Exception:
                self.preview_label.config(text="Cannot preview")
                self.preview_label.pack(fill="both", expand=True)
        else:
            size = os.path.getsize(path) if os.path.exists(path) else 0
            self.preview_label.config(
                text=f"No preview\n\n{os.path.basename(path)}\n{format_size(size)}\n{get_file_category(ext)}")
            self.preview_label.pack(fill="both", expand=True)

        # Info below
        info = get_file_info(path)
        if info and hasattr(self, "info_text"):
            self.info_text.pack(fill="x", padx=8, pady=(4, 8))
            self.info_text.config(state="normal")
            self.info_text.delete("1.0", "end")
            self.info_text.insert("1.0",
                f"File:     {os.path.basename(path)}\n"
                f"Size:     {format_size(info['size'])}\n"
                f"Modified: {info['modified']}\n"
                f"Type:     {get_file_category(ext)}")
            self.info_text.config(state="disabled")

    # ── Export ──

    def _export_dialog(self):
        if not self.duplicates:
            messagebox.showinfo("No Data", "Run a scan first.")
            return
        T = self.T
        win = tk.Toplevel(self.root)
        win.title("Export Report")
        win.geometry("320x260")
        win.configure(bg=T["bg"])
        tk.Label(win, text="Export Format", bg=T["bg"], fg=T["fg"],
                 font=("Segoe UI", 14, "bold")).pack(pady=(20, 12))
        for label, fmt in [("CSV (Excel)", "csv"), ("HTML Report", "html"),
                           ("JSON Data", "json"), ("Plain Text", "txt")]:
            ModernButton(win, text=label, width=220, height=36,
                         command=lambda f=fmt, w=win: (w.destroy(), self._export(f)),
                         font_size=10).pack(pady=4)

    def _export(self, fmt):
        ext_map = {"csv": ".csv", "html": ".html", "json": ".json", "txt": ".txt"}
        fp = filedialog.asksaveasfilename(
            defaultextension=ext_map[fmt],
            initialfile=f"duplicates_report{ext_map[fmt]}")
        if not fp:
            return
        try:
            if fmt == "csv":
                with open(fp, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    w.writerow(["Group","Filename","Size","Modified","Path","Hash","Category"])
                    for i, ((sz, hv), paths) in enumerate(sorted(
                            self.duplicates.items(), key=lambda x: x[0][0], reverse=True), 1):
                        for p in paths:
                            try: mt = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M")
                            except: mt = ""
                            w.writerow([i, os.path.basename(p), sz, mt, p, hv,
                                       get_file_category(os.path.splitext(p)[1])])
            elif fmt == "html":
                groups = len(self.duplicates)
                dupes = sum(len(v)-1 for v in self.duplicates.values())
                wasted = sum(k[0]*(len(v)-1) for k,v in self.duplicates.items())
                html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Duplicate Report</title><style>
body{{font-family:'Segoe UI',sans-serif;margin:40px;background:#0d1117;color:#e6edf3}}
h1{{color:#58a6ff}} .summary{{background:#1c2128;padding:20px;border-radius:8px;margin:20px 0}}
.summary span{{color:#58a6ff;font-weight:bold}}
table{{width:100%;border-collapse:collapse;background:#161b22;border-radius:8px}}
th{{background:#1f6feb;color:white;padding:12px;text-align:left}}
td{{padding:10px;border-bottom:1px solid #30363d}}
tr:hover{{background:#21262d}} .ga{{background:#1a2332}} .gb{{background:#1e2a1e}}
</style></head><body><h1>Duplicate Files Report</h1>
<p>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
<div class="summary"><p>Groups: <span>{groups}</span> | Duplicates: <span>{dupes}</span> | Wasted: <span>{format_size(wasted)}</span></p></div>
<table><tr><th>Group</th><th>File</th><th>Size</th><th>Modified</th><th>Type</th><th>Path</th></tr>\n"""
                for i, ((sz,hv),paths) in enumerate(sorted(self.duplicates.items(), key=lambda x:x[0][0], reverse=True),1):
                    cls = "ga" if i%2==0 else "gb"
                    for p in paths:
                        try: mt = datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d %H:%M")
                        except: mt = ""
                        html += f'<tr class="{cls}"><td>{i}</td><td>{os.path.basename(p)}</td><td>{format_size(sz)}</td><td>{mt}</td><td>{get_file_category(os.path.splitext(p)[1])}</td><td>{p}</td></tr>\n'
                html += "</table></body></html>"
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(html)
            elif fmt == "json":
                data = {"generated": datetime.now().isoformat(),
                        "total_groups": len(self.duplicates),
                        "wasted": sum(k[0]*(len(v)-1) for k,v in self.duplicates.items()),
                        "groups": []}
                for (sz,hv),paths in sorted(self.duplicates.items(), key=lambda x:x[0][0], reverse=True):
                    g = {"size": sz, "hash": hv, "files": []}
                    for p in paths:
                        try: mt = datetime.fromtimestamp(os.path.getmtime(p)).isoformat()
                        except: mt = ""
                        g["files"].append({"path": p, "modified": mt,
                                          "category": get_file_category(os.path.splitext(p)[1])})
                    data["groups"].append(g)
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            elif fmt == "txt":
                lines = ["="*60, "  DUPLICATE FILES REPORT", "="*60,
                         f"  Generated: {datetime.now()}", ""]
                for i, ((sz,hv),paths) in enumerate(sorted(self.duplicates.items(), key=lambda x:x[0][0], reverse=True),1):
                    lines.append(f"[Group {i}] {format_size(sz)} | {hv[:20]}")
                    for p in paths:
                        lines.append(f"    {p}")
                    lines.append("")
                with open(fp, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines))
            self.status_var.set(f"Exported to {fp}")
            messagebox.showinfo("Done", f"Report saved:\n{fp}")
        except OSError as e:
            messagebox.showerror("Error", str(e))

    # ── Help ──

    def _show_shortcuts(self):
        T = self.T
        win = tk.Toplevel(self.root)
        win.title("Keyboard Shortcuts")
        win.geometry("400x380")
        win.configure(bg=T["bg"])
        tk.Label(win, text="Keyboard Shortcuts", bg=T["bg"], fg=T["accent"],
                 font=("Segoe UI", 16, "bold")).pack(pady=(16, 12))
        for key, desc in [("Ctrl+O","Add folder"), ("Ctrl+S","Start scan"),
                          ("Ctrl+E","Export report"), ("Ctrl+A","Select all duplicates"),
                          ("Delete","Recycle selected"), ("F5","Refresh results"),
                          ("Escape","Stop scan"), ("Double-click","Open file"),
                          ("Right-click","Context menu")]:
            r = tk.Frame(win, bg=T["bg"])
            r.pack(fill="x", padx=24, pady=3)
            tk.Label(r, text=key, bg=T["bg3"], fg=T["accent"], font=("Consolas", 10),
                     padx=10, pady=3, width=14, anchor="center").pack(side="left")
            tk.Label(r, text=desc, bg=T["bg"], fg=T["fg"],
                     font=("Segoe UI", 10), padx=12).pack(side="left")

    def _show_about(self):
        messagebox.showinfo("About",
            f"{APP_NAME} v{APP_VERSION}\n\n"
            "Full PC duplicate file scanner\n"
            "3-phase detection | Modern dark UI\n"
            "Drive scanning | Smart selection\n"
            "Preview | Export | Statistics\n\n"
            "Built with Python & Tkinter")

    def _on_close(self):
        self.engine.stop()
        self.settings.set("window_geometry", self.root.geometry())
        self.settings.save()
        self.root.destroy()


def main():
    root = tk.Tk()
    DuplicateFinderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
