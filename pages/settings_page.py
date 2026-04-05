import customtkinter as ctk
from tkinter import filedialog, messagebox
import platform
import subprocess
import os
from components.ai_provider_card import AIProviderCard
from config.ai_provider_config import get_provider_display_list
from utils.helpers import get_ffmpeg_path


class SettingsPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.config_manager = controller.config_manager

        self.provider_cards = {}
        self.setup_ui()

    def setup_ui(self):
        # --- Tab Bar (Injected into App Navbar) ---
        self.tab_bar = ctk.CTkFrame(self.controller.navbar, fg_color="transparent", height=56)

        # Back Button
        back_btn = ctk.CTkButton(
            self.tab_bar,
            text="⬅",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=36,
            height=34,
            corner_radius=8,
            fg_color="transparent",
            text_color=("#4A5568", "#A0AEC0"),
            hover_color=("#EDF2F7", "#2D3748"),
            command=lambda: self.controller.navigate_to("home")
        )
        back_btn.pack(side="left", padx=(16, 10), pady=11)

        self.tabs = {}
        self.tab_buttons = {}
        tab_defs = [
            ("ai", "🤖 AI & Dubbing"),
            ("general", "⚙️ General"),
            ("cache", "📦 Storage"),
        ]

        for key, label in tab_defs:
            btn = ctk.CTkButton(
                self.tab_bar,
                text=label,
                font=ctk.CTkFont(size=12, weight="bold"),
                height=34,
                corner_radius=8,
                fg_color="transparent",
                border_width=1,
                border_color=("#CBD5E0", "#4A5568"),
                text_color=("#4A5568", "#A0AEC0"),
                hover_color=("#EDF2F7", "#2D3748"),
                command=lambda k=key: self._switch_tab(k),
            )
            btn.pack(side="left", padx=(0, 6), pady=11)
            self.tab_buttons[key] = btn

        # --- Content Area ---
        self.content_area = ctk.CTkFrame(self, fg_color="transparent")
        self.content_area.pack(fill="both", expand=True, padx=16, pady=(8, 12))

        # Build each tab content inside its own frame
        self._build_ai_tab()
        self._build_general_tab()
        self._build_cache_tab()

        # Show default tab
        self._switch_tab("ai")

    def mount_header(self):
        self.tab_bar.pack(side="left", fill="both", expand=True)

    def unmount_header(self):
        self.tab_bar.pack_forget()

    # =========================================
    # Tab Switching
    # =========================================
    def _switch_tab(self, key):
        # Hide all
        for k, frame in self.tabs.items():
            frame.pack_forget()
            self.tab_buttons[k].configure(
                fg_color="transparent",
                text_color=("#4A5568", "#A0AEC0"),
            )

        # Show selected
        self.tabs[key].pack(fill="both", expand=True)
        self.tab_buttons[key].configure(
            fg_color=("#3B7DD8", "#2B5EA6"),
            text_color=("white", "white"),
        )

    # =========================================
    # Tab 1: AI & Dubbing
    # =========================================
    def _build_ai_tab(self):
        tab = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.tabs["ai"] = tab

        # Use grid layout for AI tab to fit content side-by-side if needed, but wait 
        # let's try standard pack with reduced padding.

        # --- AI Model Cards ---
        roles = [
            ("🤖 Translator", "translator", "Translate video transcripts and text"),
            ("📝 Phraser", "phraser", "Generate transcripts and subtitles from audio"),
            ("🎤 Dubber", "dubber", "Generate AI voice and dubbing (TTS)")
        ]
        for name, key, desc in roles:
            card = AIProviderCard(
                tab,
                title=name,
                description=desc,
                provider_key=key,
                config=self.config_manager.config,
                on_validate_callback=self.on_validate_provider,
            )
            card.pack(fill="x", pady=(0, 8))
            self.provider_cards[key] = card

        # --- Dubbing Behavior (single bordered card) ---
        behavior_card = ctk.CTkFrame(tab, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=10,
                                     border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        behavior_card.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(behavior_card, text="🎛️ Dubbing Behavior",
            font=ctk.CTkFont(size=14, weight="bold"), anchor="w").pack(fill="x", padx=15, pady=(12, 8))

        # System Prompt
        prompt_lbl = ctk.CTkLabel(
            behavior_card, text="System Prompt (Translation Style)", font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#1a1a2e", "#E2E8F0"), anchor="w",
        )
        prompt_lbl.pack(fill="x", padx=15, pady=(0, 2))

        self.prompt_entry = ctk.CTkTextbox(
            behavior_card, height=80, font=ctk.CTkFont(size=12), corner_radius=8,
            border_width=1, border_color=("#CBD5E0", "#4A5568"),
        )
        self.prompt_entry.pack(fill="x", padx=15, pady=(0, 8))
        current_prompt = self.config_manager.get("system_prompt", "")
        if current_prompt:
            self.prompt_entry.insert("1.0", current_prompt)

        # Temperature
        temp_row = ctk.CTkFrame(behavior_card, fg_color="transparent")
        temp_row.pack(fill="x", padx=15, pady=(0, 12))

        self.temp_value_label = ctk.CTkLabel(
            temp_row,
            text=f"Temperature: {self.config_manager.get('temperature', 1.0):.1f}",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("#1a1a2e", "#E2E8F0"), anchor="w",
        )
        self.temp_value_label.pack(fill="x", pady=(0, 2))

        self.temp_slider = ctk.CTkSlider(
            temp_row, from_=0.0, to=2.0, number_of_steps=20,
            command=self._on_temp_change,
        )
        self.temp_slider.set(self.config_manager.get("temperature", 1.0))
        self.temp_slider.pack(fill="x")

        # Save Button
        save_btn = ctk.CTkButton(
            tab, text="💾  Save AI & Dubbing Settings",
            font=ctk.CTkFont(size=13, weight="bold"), height=40, corner_radius=10,
            fg_color=("#3B7DD8", "#2B5EA6"), hover_color=("#2B5EA6", "#1E4A8A"),
            command=self._save_ai_settings,
        )
        save_btn.pack(fill="x", pady=(8, 16))

    # =========================================
    # Tab 2: General & Connectivity
    # =========================================
    def _build_general_tab(self):
        tab = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.tabs["general"] = tab

        # --- YouTube Connectivity (Cookies) ---
        self._section_label(tab, "YouTube Connectivity")

        cookie_card = ctk.CTkFrame(tab, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=12, border_width=1, border_color=("#D1D5DB", "#4B5563"))
        cookie_card.pack(fill="x", pady=4)

        cookie_inner = ctk.CTkFrame(cookie_card, fg_color="transparent")
        cookie_inner.pack(fill="x", padx=14, pady=12)

        ctk.CTkLabel(cookie_inner, text="Cookies File (cookies.txt)", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=("#1a1a2e", "#E2E8F0"), anchor="w").pack(fill="x")

        ctk.CTkLabel(cookie_inner, text="Diperlukan untuk menghindari blokir YouTube (403 Forbidden)",
                     font=ctk.CTkFont(size=10), text_color="gray", anchor="w").pack(fill="x", pady=(0, 4))

        cookie_row = ctk.CTkFrame(cookie_inner, fg_color="transparent")
        cookie_row.pack(fill="x")

        current_cookie = self.config_manager.get("cookies_path", "")
        self.cookie_lbl = ctk.CTkLabel(
            cookie_row, text=current_cookie if current_cookie else "Belum dipilih",
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w",
        )
        self.cookie_lbl.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            cookie_row, text="📄 Browse", width=90, height=30, corner_radius=8,
            font=ctk.CTkFont(size=11), fg_color=("#3B7DD8", "#2B5EA6"),
            hover_color=("#2B5EA6", "#1E4A8A"), command=self._browse_cookies,
        ).pack(side="right")

        # --- About ---
        self._section_label(tab, "About")

        about_card = ctk.CTkFrame(tab, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=12, border_width=1, border_color=("#D1D5DB", "#4B5563"))
        about_card.pack(fill="x", pady=4)

        about_inner = ctk.CTkFrame(about_card, fg_color="transparent")
        about_inner.pack(fill="x", padx=14, pady=16)

        ctk.CTkLabel(about_inner, text="Vibe Coding by PRYDMUS", font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=("#3B7DD8", "#60A5FA")).pack()

    # =========================================
    # Tab 3: Cache & Maintenance
    # =========================================
    def _build_cache_tab(self):
        tab = ctk.CTkFrame(self.content_area, fg_color="transparent")
        self.tabs["cache"] = tab

        # --- Folders (Moved from General) ---
        self._section_label(tab, "Folders")

        dir_card = ctk.CTkFrame(tab, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=12, border_width=1, border_color=("#D1D5DB", "#4B5563"))
        dir_card.pack(fill="x", pady=4)

        dir_inner = ctk.CTkFrame(dir_card, fg_color="transparent")
        dir_inner.pack(fill="x", padx=14, pady=12)

        ctk.CTkLabel(dir_inner, text="Output Directory", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=("#1a1a2e", "#E2E8F0"), anchor="w").pack(fill="x")

        dir_row = ctk.CTkFrame(dir_inner, fg_color="transparent")
        dir_row.pack(fill="x", pady=(4, 0))

        self.out_dir_lbl = ctk.CTkLabel(
            dir_row, text=self.config_manager.config.get("output_dir", "./output"),
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w",
        )
        self.out_dir_lbl.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            dir_row, text="📁 Change", width=90, height=30, corner_radius=8,
            font=ctk.CTkFont(size=11), fg_color=("#3B7DD8", "#2B5EA6"),
            hover_color=("#2B5EA6", "#1E4A8A"), command=self.change_out_dir,
        ).pack(side="right")

        # --- Cache & Maintenance ---
        self._section_label(tab, "Cache")

        combined_card = ctk.CTkFrame(tab, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=12, border_width=1, border_color=("#D1D5DB", "#4B5563"))
        combined_card.pack(fill="x", pady=4)

        inner = ctk.CTkFrame(combined_card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)

        # 1. Use Video Cache
        row1 = ctk.CTkFrame(inner, fg_color="transparent")
        row1.pack(fill="x")
        ctk.CTkLabel(row1, text="Use Video Cache", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=("#1a1a2e", "#E2E8F0"), anchor="w").pack(side="left")
        
        cache_enabled = self.config_manager.get("use_video_cache", True)
        self.cache_switch = ctk.CTkSwitch(row1, text="", width=40, command=self._toggle_cache)
        if cache_enabled:
            self.cache_switch.select()
        self.cache_switch.pack(side="right")

        ctk.CTkLabel(inner, text="Jika aktif, video yang sudah pernah didownload tidak akan didownload ulang.",
                     font=ctk.CTkFont(size=10), text_color="gray", anchor="w").pack(fill="x", pady=(2, 8))

        # 2. Auto-Cleanup
        row2 = ctk.CTkFrame(inner, fg_color="transparent")
        row2.pack(fill="x")
        ctk.CTkLabel(row2, text="Auto-Cleanup Temp Files", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=("#1a1a2e", "#E2E8F0"), anchor="w").pack(side="left")

        auto_cleanup = self.config_manager.get("auto_cleanup", True)
        self.cleanup_switch = ctk.CTkSwitch(row2, text="", width=40, command=self._toggle_auto_cleanup)
        if auto_cleanup:
            self.cleanup_switch.select()
        self.cleanup_switch.pack(side="right")

        ctk.CTkLabel(inner, text="Hapus file sementara secara otomatis setelah proses dubbing selesai.",
                     font=ctk.CTkFont(size=10), text_color="gray", anchor="w").pack(fill="x", pady=(2, 8))

        # 3. Temp File Size Info
        import os
        from pathlib import Path
        output_dir = Path(self.config_manager.get("output_dir", "./output"))
        temp_dir = output_dir / ".temp"
        temp_size = 0
        if temp_dir.exists():
            for f in temp_dir.rglob("*"):
                if f.is_file():
                    temp_size += f.stat().st_size
        size_str = f"{temp_size / 1024 / 1024:.1f} MB" if temp_size > 0 else "Kosong"

        self.temp_size_label = ctk.CTkLabel(
            inner, text=f"Temp folder size: {size_str}",
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w",
        )
        self.temp_size_label.pack(fill="x", pady=(4, 8))

        # 4. Clear Button
        ctk.CTkButton(
            inner, text="🗑  Clear All Temp Files",
            font=ctk.CTkFont(size=12, weight="bold"), height=36, corner_radius=8,
            fg_color=("#E53E3E", "#C53030"), hover_color=("#C53030", "#9B2C2C"),
            command=self._clear_temp_files,
        ).pack(fill="x", pady=(4, 0))



    # =========================================
    # Helpers
    # =========================================
    def _section_label(self, parent, text):
        lbl = ctk.CTkLabel(
            parent, text=text, font=ctk.CTkFont(size=16, weight="bold"),
            text_color=("#1a1a2e", "#E2E8F0"), anchor="w",
        )
        lbl.pack(fill="x", pady=(12, 4))
        return lbl

    def _on_temp_change(self, value):
        self.temp_value_label.configure(text=f"Temperature: {value:.1f}")

    def _detect_gpu(self):
        """Detect GPU hardware and FFmpeg encoder support"""
        system = platform.system()
        gpu_name = "Unknown"
        encoder_supported = False
        
        try:
            # 1. Get Hardware Name
            if system == "Darwin":
                cmd = "system_profiler SPDisplaysDataType | grep 'Chipset Model' | head -n 1 | awk -F': ' '{print $2}'"
                gpu_name = subprocess.check_output(cmd, shell=True).decode().strip()
            elif system == "Windows":
                cmd = "wmic path win32_VideoController get name"
                output = subprocess.check_output(cmd, shell=True).decode().split('\n')
                if len(output) > 1: gpu_name = output[1].strip()
            elif system == "Linux":
                cmd = "lspci | grep -i vga | head -n 1 | awk -F': ' '{print $2}'"
                gpu_name = subprocess.check_output(cmd, shell=True).decode().strip()

            # 2. Check FFmpeg encoders
            ffmpeg_path = get_ffmpeg_path()
            encoders_out = subprocess.check_output([ffmpeg_path, "-hide_banner", "-encoders"], stderr=subprocess.STDOUT).decode()
            
            # Check for common hardware encoders
            hardware_encoders = ["h264_videotoolbox", "h264_nvenc", "h264_qsv", "h264_amf"]
            for enc in hardware_encoders:
                if enc in encoders_out:
                    encoder_supported = True
                    break
        except Exception as e:
            print(f"GPU Detection error: {e}")
            
        return gpu_name or "Not detected", encoder_supported

    # =========================================
    # Actions
    # =========================================
    def change_out_dir(self):
        dir_path = filedialog.askdirectory(title="Select Output Directory")
        if dir_path:
            self.config_manager.set("output_dir", dir_path)
            self.out_dir_lbl.configure(text=dir_path)

    def _browse_cookies(self):
        path = filedialog.askopenfilename(
            title="Select cookies.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if path:
            self.config_manager.set("cookies_path", path)
            self.cookie_lbl.configure(text=path)
            messagebox.showinfo("Success", "Cookies file berhasil disimpan!")

    def _toggle_cache(self):
        enabled = self.cache_switch.get() == 1
        self.config_manager.set("use_video_cache", enabled)

    def _toggle_auto_cleanup(self):
        enabled = self.cleanup_switch.get() == 1
        self.config_manager.set("auto_cleanup", enabled)

    def _save_ai_settings(self):
        # Save system prompt
        prompt = self.prompt_entry.get("1.0", "end-1c").strip()
        self.config_manager.set("system_prompt", prompt)

        # Save temperature
        temp = self.temp_slider.get()
        self.config_manager.set("temperature", round(temp, 1))

        messagebox.showinfo("Success", "AI & Dubbing settings berhasil disimpan!")

    def _clear_temp_files(self):
        if not messagebox.askyesno("Confirm", "Hapus semua file sementara di folder .temp?"):
            return

        import shutil
        from pathlib import Path
        output_dir = Path(self.config_manager.get("output_dir", "./output"))
        temp_dir = output_dir / ".temp"

        if temp_dir.exists():
            shutil.rmtree(temp_dir)
            temp_dir.mkdir(exist_ok=True)

        self.temp_size_label.configure(text="Temp folder size: Kosong")
        messagebox.showinfo("Success", "File sementara berhasil dihapus!")

    def on_validate_provider(self, provider_key, provider_config):
        ai_providers = self.config_manager.get("ai_providers", {})
        if provider_key not in ai_providers:
            ai_providers[provider_key] = {}

        ai_providers[provider_key].update(provider_config)
        self.config_manager.set("ai_providers", ai_providers)

        messagebox.showinfo("Success", f"{provider_key} configuration validated and saved!")

    def apply_url_key_to_all(self, url, api_key):
        ai_providers = self.config_manager.get("ai_providers", {})
        for key in ai_providers:
            ai_providers[key]["base_url"] = url
            ai_providers[key]["api_key"] = api_key

            if key in self.provider_cards:
                self.provider_cards[key].url_entry.delete(0, "end")
                self.provider_cards[key].url_entry.insert(0, url)
                self.provider_cards[key].key_entry.delete(0, "end")
                self.provider_cards[key].key_entry.insert(0, api_key)

        self.config_manager.set("ai_providers", ai_providers)
        messagebox.showinfo("Success", "URL and API Key applied to all providers!")
