"""
FreeDubbing - Home Page
Redesigned UI matching the reference mockup with thumbnail preview,
video info display, language selectors with flags, and dubbing controls.
"""

import customtkinter as ctk
import threading
import io
import os
import re
from pathlib import Path
from tkinter import messagebox

# Language configuration with flags and display names
LANGUAGES = {
    "en": {"name": "Inggris", "flag": "🇬🇧", "code": "en"},
    "id": {"name": "Indonesia", "flag": "🇮🇩", "code": "id"},
    "ja": {"name": "Jepang", "flag": "🇯🇵", "code": "ja"},
    "ko": {"name": "Korea", "flag": "🇰🇷", "code": "ko"},
    "zh": {"name": "Mandarin", "flag": "🇨🇳", "code": "zh"},
    "es": {"name": "Spanyol", "flag": "🇪🇸", "code": "es"},
    "fr": {"name": "Prancis", "flag": "🇫🇷", "code": "fr"},
    "de": {"name": "Jerman", "flag": "🇩🇪", "code": "de"},
    "pt": {"name": "Portugis", "flag": "🇧🇷", "code": "pt"},
    "hi": {"name": "Hindi", "flag": "🇮🇳", "code": "hi"},
    "ar": {"name": "Arab", "flag": "🇸🇦", "code": "ar"},
    "ru": {"name": "Rusia", "flag": "🇷🇺", "code": "ru"},
    "th": {"name": "Thailand", "flag": "🇹🇭", "code": "th"},
    "vi": {"name": "Vietnam", "flag": "🇻🇳", "code": "vi"},
    "ms": {"name": "Melayu", "flag": "🇲🇾", "code": "ms"},
}

def _get_lang_display(code):
    lang = LANGUAGES.get(code, {"flag": "🏳️", "name": code.upper()})
    return f"{lang['flag']}  {lang['name']}"

def _get_lang_values():
    return [_get_lang_display(code) for code in LANGUAGES]

def _code_from_display(display_text):
    for code, lang in LANGUAGES.items():
        if lang['name'] in display_text:
            return code
    return "en"


class HomePage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.video_info = None
        self.thumbnail_image = None
        self.thumbnail_label = None
        self._fetch_thread = None
        self.setup_ui()
        
    def setup_ui(self):
        # Main scrollable container
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.pack(fill="both", expand=True, padx=30, pady=20)
        
        # Two-column layout: left (URL + thumbnail) | right (controls)
        self.columns = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.columns.pack(fill="both", expand=True)
        
        # Left column
        self.left_col = ctk.CTkFrame(self.columns, fg_color="transparent")
        self.left_col.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self._build_url_section()
        self._build_thumbnail_panel()
        
        # Right column
        self._build_controls_panel()
        
    def _build_url_section(self):
        """URL input card in the left column"""
        url_card = ctk.CTkFrame(
            self.left_col,
            corner_radius=14,
            border_width=1,
            border_color=("#D1D5DB", "#3F3F46"),
            fg_color=("#F9FAFB", "#1C1C24")
        )
        url_card.pack(fill="x", pady=(0, 10))
        
        # Title label
        title_label = ctk.CTkLabel(
            url_card,
            text="Input URL Video YouTube",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#1a1a2e", "#E0E0E0")
        )
        title_label.pack(pady=(14, 8))
        
        # URL input row
        url_row = ctk.CTkFrame(url_card, fg_color="transparent")
        url_row.pack(fill="x", padx=16, pady=(0, 14))
        
        self.url_var = ctk.StringVar()
        self.url_entry = ctk.CTkEntry(
            url_row,
            height=40,
            textvariable=self.url_var,
            placeholder_text="https://www.youtube.com/watch?. . . .",
            font=ctk.CTkFont(size=13),
            corner_radius=10,
            border_color=("#CBD5E0", "#4A5568"),
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        
        self.paste_btn = ctk.CTkButton(
            url_row,
            text="📋",
            font=ctk.CTkFont(size=13, weight="bold"),
            height=40,
            width=40,
            corner_radius=10,
            fg_color="transparent",
            border_width=1,
            border_color=("#CBD5E0", "#4A5568"),
            text_color=("#4A5568", "#A0AEC0"),
            hover_color=("#EDF2F7", "#2D3748"),
            command=self._paste_from_clipboard
        )
        self.paste_btn.pack(side="right")
        
        # Auto-detect URL changes with debounce
        self._debounce_id = None
        self._last_fetched_url = ""
        self.url_var.trace_add("write", self._on_url_changed)
        
    def _build_thumbnail_panel(self):
        """Left panel: Video thumbnail and info (below URL input)"""
        self.thumb_card = ctk.CTkFrame(
            self.left_col,
            corner_radius=14,
            border_width=1,
            border_color=("#D1D5DB", "#3F3F46"),
            fg_color=("#F9FAFB", "#1C1C24")
        )
        self.thumb_card.pack(fill="both", expand=True, pady=(10, 0))
        
        # Thumbnail placeholder
        self.thumb_container = ctk.CTkFrame(
            self.thumb_card,
            fg_color=("#E8EDF3", "#2D3748"),
            corner_radius=10,
            height=220
        )
        self.thumb_container.pack(fill="x", padx=16, pady=(16, 10))
        self.thumb_container.pack_propagate(False)
        
        # Placeholder content (before video loaded)
        self.thumb_placeholder = ctk.CTkLabel(
            self.thumb_container,
            text="🎬\n\nPaste URL untuk melihat preview",
            font=ctk.CTkFont(size=13),
            text_color=("#718096", "#A0AEC0"),
            justify="center"
        )
        self.thumb_placeholder.place(relx=0.5, rely=0.5, anchor="center")
        
        # Video Title
        self.title_label = ctk.CTkLabel(
            self.thumb_card,
            text="",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=("#1a1a2e", "#E2E8F0"),
            wraplength=350,
            justify="left",
            anchor="w"
        )
        self.title_label.pack(fill="x", padx=16, pady=(4, 2), anchor="w")
        
        # Video info row (duration + language)
        self.info_frame = ctk.CTkFrame(self.thumb_card, fg_color="transparent")
        self.info_frame.pack(fill="x", padx=16, pady=(0, 16), anchor="w")
        
        self.duration_label = ctk.CTkLabel(
            self.info_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("#718096", "#94A3B8")
        )
        self.duration_label.pack(side="left", padx=(0, 12))
        
        self.lang_detected_label = ctk.CTkLabel(
            self.info_frame,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("#718096", "#94A3B8")
        )
        self.lang_detected_label.pack(side="left")
        
    def _build_controls_panel(self):
        """Right panel: Language selectors, start button, and nav shortcuts"""
        # Right column container
        right_col = ctk.CTkFrame(self.columns, fg_color="transparent", width=320)
        right_col.pack(side="right", fill="y")
        right_col.pack_propagate(False)
        
        controls_card = ctk.CTkFrame(
            right_col,
            corner_radius=14,
            border_width=1,
            border_color=("#D1D5DB", "#3F3F46"),
            fg_color=("#F9FAFB", "#1C1C24"),
        )
        controls_card.pack(fill="both", expand=True)
        
        inner = ctk.CTkFrame(controls_card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=16, pady=16)
        
        # --- Source Language ---
        src_label = ctk.CTkLabel(
            inner,
            text="Bahasa Asal",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#1a1a2e", "#E2E8F0"),
            anchor="w"
        )
        src_label.pack(fill="x", pady=(6, 4))
        
        self.source_lang_combo = ctk.CTkComboBox(
            inner,
            values=_get_lang_values(),
            height=38,
            font=ctk.CTkFont(size=13),
            dropdown_font=ctk.CTkFont(size=12),
            corner_radius=10,
            border_color=("#CBD5E0", "#4A5568"),
            button_color=("#CBD5E0", "#4A5568"),
            state="readonly"
        )
        self.source_lang_combo.set(_get_lang_display("en"))
        self.source_lang_combo.pack(fill="x", pady=(0, 6))
        
        # --- Swap Button ---
        swap_frame = ctk.CTkFrame(inner, fg_color="transparent")
        swap_frame.pack(fill="x", pady=2)
        
        swap_btn = ctk.CTkButton(
            swap_frame,
            text="⇅  Tukar Bahasa",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=30,
            width=140,
            corner_radius=8,
            fg_color="transparent",
            border_width=1,
            border_color=("#CBD5E0", "#4A5568"),
            text_color=("#4A5568", "#A0AEC0"),
            hover_color=("#EDF2F7", "#2D3748"),
            command=self.swap_languages
        )
        swap_btn.pack(anchor="e")
        
        # --- Target Language ---
        tgt_label = ctk.CTkLabel(
            inner,
            text="Bahasa Tujuan (Dubbing)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("#1a1a2e", "#E2E8F0"),
            anchor="w"
        )
        tgt_label.pack(fill="x", pady=(6, 4))
        
        self.target_lang_combo = ctk.CTkComboBox(
            inner,
            values=_get_lang_values(),
            height=38,
            font=ctk.CTkFont(size=13),
            dropdown_font=ctk.CTkFont(size=12),
            corner_radius=10,
            border_color=("#CBD5E0", "#4A5568"),
            button_color=("#CBD5E0", "#4A5568"),
            state="readonly"
        )
        self.target_lang_combo.set(_get_lang_display("id"))
        self.target_lang_combo.pack(fill="x", pady=(0, 14))

        self.start_btn = ctk.CTkButton(
            inner,
            text="🔊  Mulai Proses Dubbing",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=46,
            corner_radius=10,
            fg_color=("#3B7DD8", "#2B5EA6"),
            hover_color=("#2B5EA6", "#1E4A8A"),
            command=self.start_process,
            state="disabled"
        )
        self.start_btn.pack(fill="x", pady=(0, 8))
        
        # Status label
        self.status_label = ctk.CTkLabel(
            inner,
            text="Paste URL lalu klik 'Muat Video' untuk memulai",
            font=ctk.CTkFont(size=11),
            text_color=("#718096", "#94A3B8"),
            wraplength=280
        )
        self.status_label.pack(fill="x")
        
        # --- Navigation buttons below the card ---
        nav_row = ctk.CTkFrame(right_col, fg_color="transparent", height=40)
        nav_row.pack(fill="x", pady=(8, 0))
        
        settings_btn = ctk.CTkButton(
            nav_row,
            text="⚙️ Settings",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=34,
            corner_radius=8,
            fg_color="transparent",
            border_width=1,
            border_color=("#CBD5E0", "#4A5568"),
            text_color=("#4A5568", "#A0AEC0"),
            hover_color=("#EDF2F7", "#2D3748"),
            command=lambda: self.controller.navigate_to("settings")
        )
        settings_btn.pack(side="left", fill="x", expand=True, padx=(0, 4))
        
        api_btn = ctk.CTkButton(
            nav_row,
            text="🔌 Status",
            font=ctk.CTkFont(size=12, weight="bold"),
            height=34,
            corner_radius=8,
            fg_color="transparent",
            border_width=1,
            border_color=("#CBD5E0", "#4A5568"),
            text_color=("#4A5568", "#A0AEC0"),
            hover_color=("#EDF2F7", "#2D3748"),
            command=lambda: self.controller.navigate_to("status")
        )
        api_btn.pack(side="right", fill="x", expand=True, padx=(4, 0))
        
    # ===========================
    # Event Handlers
    # ===========================
    
    def swap_languages(self):
        """Swap source and target languages"""
        src = self.source_lang_combo.get()
        tgt = self.target_lang_combo.get()
        self.source_lang_combo.set(tgt)
        self.target_lang_combo.set(src)
        
    def _paste_from_clipboard(self):
        """Paste URL from clipboard into the entry"""
        try:
            clipboard = self.clipboard_get()
            if clipboard:
                self.url_var.set(clipboard.strip())
        except Exception:
            pass
    
    def _on_url_changed(self, *args):
        """Called when URL entry text changes — debounce then auto-load"""
        if self._debounce_id:
            self.after_cancel(self._debounce_id)
        self._debounce_id = self.after(800, self._try_auto_load)
    
    def _try_auto_load(self):
        """Auto-load video if a valid YouTube URL is detected"""
        url = self.url_var.get().strip()
        if not url or url == self._last_fetched_url:
            return
        if "youtube.com/watch" not in url and "youtu.be/" not in url:
            return
        self._last_fetched_url = url
        self.on_load_video()

    def on_load_video(self):
        """Fetch video metadata"""
        url = self.url_var.get().strip()
        if not url:
            return
            
        if "youtube.com" not in url and "youtu.be" not in url:
            return
        
        # Show loading state
        self.paste_btn.configure(state="disabled")
        self.start_btn.configure(state="disabled")
        self.status_label.configure(text="⏳ Mengambil informasi video...")
        self.title_label.configure(text="")
        self.duration_label.configure(text="")
        self.lang_detected_label.configure(text="")
        self.thumb_placeholder.configure(text="⏳\n\nMemuat video info...")
        if self.thumbnail_label:
            self.thumbnail_label.destroy()
            self.thumbnail_label = None
        self.thumb_placeholder.place(relx=0.5, rely=0.5, anchor="center")
        
        # Fetch in background thread
        self._fetch_thread = threading.Thread(target=self._fetch_video_info, args=(url,), daemon=True)
        self._fetch_thread.start()
        
    def _fetch_video_info(self, url):
        """Background thread: Fetch video metadata using yt-dlp"""
        try:
            info = None
            try:
                import yt_dlp
                ydl_opts = {
                    'quiet': True,
                    'no_warnings': True,
                    'extract_flat': False,
                    'skip_download': True,
                }
                
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
            except ImportError:
                # Fallback to CLI
                import subprocess
                import json
                try:
                    result = subprocess.run(["yt-dlp", "--dump-json", "--no-warnings", url], capture_output=True, text=True, check=True)
                    info = json.loads(result.stdout)
                except Exception as e:
                    self.after(0, lambda: self._on_fetch_error(f"Gagal mengambil info video via CLI: {str(e)}"))
                    return
                
            if not info:
                self.after(0, lambda: self._on_fetch_error("Tidak dapat mengambil informasi video."))
                return
                
            title = info.get("title", "Tidak tersedia")
            duration_seconds = info.get("duration", 0) or 0
            thumbnail_url = info.get("thumbnail", "")
            channel = info.get("channel", "")
            
            # Detect video language
            original_lang = info.get("language", "")
            if not original_lang:
                # Try to detect from subtitles or other metadata
                subs = info.get("subtitles", {})
                auto_caps = info.get("automatic_captions", {})
                if subs:
                    original_lang = list(subs.keys())[0] if subs else ""
                elif auto_caps:
                    original_lang = list(auto_caps.keys())[0] if auto_caps else ""
            
            # Format duration
            if duration_seconds > 0:
                hours = int(duration_seconds // 3600)
                minutes = int((duration_seconds % 3600) // 60)
                seconds = int(duration_seconds % 60)
                if hours > 0:
                    duration_str = f"{hours}:{minutes:02d}:{seconds:02d}"
                else:
                    duration_str = f"{minutes}:{seconds:02d}"
            else:
                duration_str = "N/A"
                
            # Build video info dict
            self.video_info = {
                "title": title,
                "duration": duration_seconds,
                "duration_str": duration_str,
                "thumbnail_url": thumbnail_url,
                "channel": channel,
                "language": original_lang,
                "url": url
            }
            
            # Download thumbnail
            thumb_image = None
            if thumbnail_url:
                try:
                    import urllib.request
                    from PIL import Image
                    
                    req = urllib.request.Request(thumbnail_url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        image_data = resp.read()
                    
                    pil_image = Image.open(io.BytesIO(image_data))
                    
                    # Resize to fit the container (roughly 400x220)
                    target_w = 400
                    target_h = 220
                    pil_image = pil_image.resize((target_w, target_h), Image.LANCZOS)
                    
                    thumb_image = ctk.CTkImage(
                        light_image=pil_image,
                        dark_image=pil_image,
                        size=(target_w, target_h)
                    )
                except Exception as e:
                    print(f"Thumbnail download error: {e}")
                    thumb_image = None
            
            # Update UI on main thread
            self.after(0, lambda: self._on_fetch_success(thumb_image))
            
        except Exception as e:
            self.after(0, lambda: self._on_fetch_error(str(e)))
    
    def _on_fetch_success(self, thumb_image=None):
        """Update UI with fetched video information"""
        self.paste_btn.configure(state="normal")
        
        if not self.video_info:
            return
            
        # Update title
        self.title_label.configure(text=self.video_info["title"])
        
        # Update duration
        self.duration_label.configure(text=f"⏱  {self.video_info['duration_str']}")
        
        # Update detected language
        lang_code = self.video_info.get("language", "")
        if lang_code and lang_code in LANGUAGES:
            lang_info = LANGUAGES[lang_code]
            self.lang_detected_label.configure(text=f"{lang_info['flag']}  Bahasa: {lang_info['name']}")
            # Auto-set source language
            self.source_lang_combo.set(_get_lang_display(lang_code))
        elif lang_code:
            self.lang_detected_label.configure(text=f"🌐  Bahasa: {lang_code.upper()}")
        else:
            self.lang_detected_label.configure(text="🌐  Bahasa: Tidak terdeteksi")
        
        # Update thumbnail
        if thumb_image:
            self.thumb_placeholder.place_forget()
            
            if self.thumbnail_label:
                self.thumbnail_label.destroy()
                
            self.thumbnail_label = ctk.CTkLabel(
                self.thumb_container,
                text="",
                image=thumb_image
            )
            self.thumbnail_label.place(relx=0.5, rely=0.5, anchor="center")
            
            # Store reference to prevent garbage collection
            self.thumbnail_image = thumb_image
        else:
            self.thumb_placeholder.configure(text="🎬\n\nThumbnail tidak tersedia")
        
        # Enable start button
        self.start_btn.configure(state="normal")
        self.status_label.configure(text="✅ Video siap! Klik 'Mulai Proses Dubbing' untuk memulai.")
        
    def _on_fetch_error(self, error_msg):
        """Handle fetch error"""
        self.paste_btn.configure(state="normal")
        self.status_label.configure(text=f"❌ Gagal: {error_msg[:80]}")
        self.thumb_placeholder.configure(text="❌\n\nGagal memuat video")
        self.start_btn.configure(state="disabled")
        
    def start_process(self):
        """Start the dubbing process"""
        if not self.video_info:
            messagebox.showerror("Error", "Muat video terlebih dahulu!")
            return
            
        url = self.video_info.get("url", self.url_entry.get().strip())
        if not url:
            messagebox.showerror("Error", "Masukkan URL YouTube terlebih dahulu!")
            return
            
        src = _code_from_display(self.source_lang_combo.get())
        tgt = _code_from_display(self.target_lang_combo.get())
        
        if src == tgt:
            messagebox.showwarning("Peringatan", "Bahasa asal dan bahasa tujuan tidak boleh sama!")
            return
        
        self.controller.start_dubbing(url, src, tgt)
