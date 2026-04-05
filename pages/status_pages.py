"""
Status pages for API and Library checking
"""

import threading
import subprocess
import customtkinter as ctk
from tkinter import messagebox

from utils.helpers import get_ffmpeg_path, get_ytdlp_path


class APIStatusPage(ctk.CTkFrame):
    """API Status page - check OpenAI API status"""
    
    def __init__(self, parent, get_client_callback, get_config_callback, get_youtube_status_callback, on_back_callback, refresh_icon=None):
        super().__init__(parent, fg_color="transparent")
        self.get_client = get_client_callback
        self.get_config = get_config_callback
        self.get_youtube_status = get_youtube_status_callback # Keep param for signature but unused
        self.on_back = on_back_callback
        self.refresh_icon = refresh_icon
        
        self.create_ui()
    
    def create_ui(self):
        """Create the API status page UI"""
        
        # --- Clean Native Header ---
        header_frame = ctk.CTkFrame(self, fg_color="transparent", height=50)
        header_frame.pack(fill="x", padx=16, pady=(10, 10))
        header_frame.pack_propagate(False)
        
        # Back Button
        back_btn = ctk.CTkButton(
            header_frame, text="⬅", font=ctk.CTkFont(size=14, weight="bold"),
            width=36, height=34, corner_radius=8, fg_color="transparent",
            text_color=("#4A5568", "#A0AEC0"), hover_color=("#EDF2F7", "#2D3748"),
            command=self.on_back
        )
        back_btn.pack(side="left", padx=(0, 10))
        
        # Title
        ctk.CTkLabel(
            header_frame, text="System Status", font=ctk.CTkFont(size=20, weight="bold")
        ).pack(side="left")
        
        # Refresh Button
        refresh_btn = ctk.CTkButton(
            header_frame, text="↻ Refresh", font=ctk.CTkFont(size=12, weight="bold"),
            height=34, corner_radius=8, fg_color=("#3B7DD8", "#2B5EA6"),
            hover_color=("#2B5EA6", "#1E4A8A"), command=self.refresh_status
        )
        refresh_btn.pack(side="right")
        
        # --- Main Content Area ---
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=16, pady=0)
        self.main_scroll = main # Keep ref for accessible scroll if ever needed, but it's not scrollable anymore
        
        # ===== AI API Section =====
        ai_section = ctk.CTkFrame(main, fg_color=("gray90", "gray17"))
        ai_section.pack(fill="x", pady=(0, 5))
        
        ctk.CTkLabel(ai_section, text="AI API Connectors", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=15, pady=(8, 4))
        
        # AI API cards row (3 cards horizontal)
        ai_cards_frame = ctk.CTkFrame(ai_section, fg_color="transparent")
        ai_cards_frame.pack(fill="x", padx=10, pady=(0, 8))
        ai_cards_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="ai")
        
        # Translator card
        trans_card = ctk.CTkFrame(ai_cards_frame, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=8,
                                  border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        trans_card.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(trans_card, text="🤖 Translator", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.trans_status_label = ctk.CTkLabel(trans_card, text="Checking...", font=ctk.CTkFont(size=10), text_color="gray")
        self.trans_status_label.pack(anchor="w", padx=10)
        self.trans_info_label = ctk.CTkLabel(trans_card, text="", font=ctk.CTkFont(size=9), text_color="gray")
        self.trans_info_label.pack(anchor="w", padx=10, pady=(0, 6))
        
        # Phraser card
        cm_card = ctk.CTkFrame(ai_cards_frame, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=8,
                               border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        cm_card.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(cm_card, text="📝 Phraser", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.cm_status_label = ctk.CTkLabel(cm_card, text="Checking...", font=ctk.CTkFont(size=10), text_color="gray")
        self.cm_status_label.pack(anchor="w", padx=10)
        self.cm_info_label = ctk.CTkLabel(cm_card, text="", font=ctk.CTkFont(size=9), text_color="gray")
        self.cm_info_label.pack(anchor="w", padx=10, pady=(0, 6))
        
        # Dubber card
        hm_card = ctk.CTkFrame(ai_cards_frame, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=8,
                               border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        hm_card.grid(row=0, column=2, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(hm_card, text="🎤 Dubber", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.hm_status_label = ctk.CTkLabel(hm_card, text="Checking...", font=ctk.CTkFont(size=10), text_color="gray")
        self.hm_status_label.pack(anchor="w", padx=10)
        self.hm_info_label = ctk.CTkLabel(hm_card, text="", font=ctk.CTkFont(size=9), text_color="gray")
        self.hm_info_label.pack(anchor="w", padx=10, pady=(0, 6))
        
        # ===== Library Section =====
        lib_section = ctk.CTkFrame(main, fg_color=("gray90", "gray17"))
        lib_section.pack(fill="x", pady=5)
        
        ctk.CTkLabel(lib_section, text="System Libraries & Config", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=15, pady=(8, 4))
        
        # Library cards row (3 cards horizontal)
        lib_cards_frame = ctk.CTkFrame(lib_section, fg_color="transparent")
        lib_cards_frame.pack(fill="x", padx=10, pady=(0, 8))
        lib_cards_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="lib")
        
        # yt-dlp card
        ytdlp_card = ctk.CTkFrame(lib_cards_frame, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=8,
                                  border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        ytdlp_card.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(ytdlp_card, text="📦 yt-dlp", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.ytdlp_status_label = ctk.CTkLabel(ytdlp_card, text="Checking...", font=ctk.CTkFont(size=10), text_color="gray")
        self.ytdlp_status_label.pack(anchor="w", padx=10)
        self.ytdlp_info_label = ctk.CTkLabel(ytdlp_card, text="", font=ctk.CTkFont(size=9), text_color="gray")
        self.ytdlp_info_label.pack(anchor="w", padx=10, pady=(0, 6))
        
        # FFmpeg card
        ffmpeg_card = ctk.CTkFrame(lib_cards_frame, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=8,
                                   border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        ffmpeg_card.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        self.ffmpeg_card = ffmpeg_card
        ctk.CTkLabel(ffmpeg_card, text="🎬 FFmpeg Suite", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.ffmpeg_status_label = ctk.CTkLabel(ffmpeg_card, text="Checking...", font=ctk.CTkFont(size=10), text_color="gray")
        self.ffmpeg_status_label.pack(anchor="w", padx=10)
        self.ffmpeg_info_label = ctk.CTkLabel(ffmpeg_card, text="", font=ctk.CTkFont(size=9), text_color="gray")
        self.ffmpeg_info_label.pack(anchor="w", padx=10, pady=(0, 0))
        
        self.ffmpeg_components_frame = ctk.CTkFrame(ffmpeg_card, fg_color="transparent")
        self.ffmpeg_components_frame.pack(fill="x", padx=10, pady=(5, 5))
        
        self.ffmpeg_exe_label = ctk.CTkLabel(self.ffmpeg_components_frame, text="", font=ctk.CTkFont(size=8), text_color="gray")
        self.ffmpeg_exe_label.pack(anchor="w")
        self.ffprobe_exe_label = ctk.CTkLabel(self.ffmpeg_components_frame, text="", font=ctk.CTkFont(size=8), text_color="gray")
        self.ffprobe_exe_label.pack(anchor="w")
        self.ffplay_exe_label = ctk.CTkLabel(self.ffmpeg_components_frame, text="", font=ctk.CTkFont(size=8), text_color="gray")
        self.ffplay_exe_label.pack(anchor="w")
        
        self.ffmpeg_download_btn = ctk.CTkButton(ffmpeg_card, text="📥 Download FFmpeg", height=26, font=ctk.CTkFont(size=10),
            command=self.download_ffmpeg, fg_color=("#3B8ED0", "#1F6AA5"))
        self.ffmpeg_reinstall_btn = ctk.CTkButton(ffmpeg_card, text="🔄 Reinstall", height=26, font=ctk.CTkFont(size=10),
            command=self.download_ffmpeg, fg_color=("#FF8C00", "#CC7000"))
        self.ffmpeg_progress = ctk.CTkProgressBar(ffmpeg_card, height=6)
        self.ffmpeg_progress_label = ctk.CTkLabel(ffmpeg_card, text="", font=ctk.CTkFont(size=8), text_color="gray")
        
        # YouTube Cookies card
        cookie_card = ctk.CTkFrame(lib_cards_frame, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=8,
                                   border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        cookie_card.grid(row=0, column=2, padx=5, pady=5, sticky="nsew")
        ctk.CTkLabel(cookie_card, text="🍪 YouTube Cookies", font=ctk.CTkFont(size=11, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        self.cookie_status_label = ctk.CTkLabel(cookie_card, text="Checking...", font=ctk.CTkFont(size=10), text_color="gray")
        self.cookie_status_label.pack(anchor="w", padx=10)
        self.cookie_info_label = ctk.CTkLabel(cookie_card, text="", font=ctk.CTkFont(size=9), text_color="gray")
        self.cookie_info_label.pack(anchor="w", padx=10, pady=(0, 6))
    
    def update_status(self, youtube_connected, youtube_channel):
        """Update YouTube connection status (deprecated - now uses callback)"""
        pass
    
    def refresh_status(self):
        """Refresh AI & Library status"""
        # Reset to checking state - AI API
        self.trans_status_label.configure(text="Checking...", text_color="gray")
        self.trans_info_label.configure(text="")
        self.cm_status_label.configure(text="Checking...", text_color="gray")
        self.cm_info_label.configure(text="")
        self.hm_status_label.configure(text="Checking...", text_color="gray")
        self.hm_info_label.configure(text="")
        
        # Reset Library
        self.ytdlp_status_label.configure(text="Checking...", text_color="gray")
        self.ytdlp_info_label.configure(text="")
        self.ffmpeg_status_label.configure(text="Checking...", text_color="gray")
        self.ffmpeg_info_label.configure(text="")
        self.ffmpeg_exe_label.configure(text="")
        self.ffprobe_exe_label.configure(text="")
        self.ffplay_exe_label.configure(text="")
        
        # Reset Cookies
        self.cookie_status_label.configure(text="Checking...", text_color="gray")
        self.cookie_info_label.configure(text="")
        
        # Hide download buttons
        self.ffmpeg_download_btn.pack_forget()
        self.ffmpeg_reinstall_btn.pack_forget()
        
        def check_status():
            from openai import OpenAI
            
            # Get config
            config = self.get_config()
            ai_providers = config.get("ai_providers", {})
            
            # Check each AI provider
            providers_to_check = [
                ("translator", self.trans_status_label, self.trans_info_label),
                ("phraser", self.cm_status_label, self.cm_info_label),
                ("dubber", self.hm_status_label, self.hm_info_label)
            ]
            
            for provider_key, status_label, info_label in providers_to_check:
                provider_config = ai_providers.get(provider_key, {})
                api_key = provider_config.get("api_key", "")
                base_url = provider_config.get("base_url", "https://api.openai.com/v1")
                model = provider_config.get("model", "N/A")
                
                if not api_key:
                    self.after(0, lambda sl=status_label, il=info_label: (
                        sl.configure(text="✗ Not configured", text_color="orange"),
                        il.configure(text="Configure in Settings")
                    ))
                    continue
                
                try:
                    client = OpenAI(api_key=api_key, base_url=base_url)
                    
                    try:
                        models_response = client.models.list()
                        available_models = [m.id for m in models_response.data]
                        
                        if model in available_models:
                            self.after(0, lambda sl=status_label, il=info_label, m=model: (
                                sl.configure(text="✓ Connected", text_color="green"),
                                il.configure(text=f"Model: {m}")
                            ))
                        else:
                            self.after(0, lambda sl=status_label, il=info_label, m=model: (
                                sl.configure(text="⚠ Model not found", text_color="orange"),
                                il.configure(text=f"Model: {m}")
                            ))
                    except Exception as list_error:
                        error_str = str(list_error).lower()
                        if any(x in error_str for x in ['connection', 'timeout', 'unreachable', 'invalid', 'unauthorized', 'authentication', 'api key', 'not found', '404', '401', '403', '500', '502', '503', 'error code']):
                            raise list_error
                        else:
                            self.after(0, lambda sl=status_label, il=info_label, m=model: (
                                sl.configure(text="✓ Configured", text_color="green"),
                                il.configure(text=f"Model: {m}")
                            ))
                    
                except Exception as e:
                    error_msg = str(e)[:40]
                    self.after(0, lambda sl=status_label, il=info_label, err=error_msg: (
                        sl.configure(text="✗ Error", text_color="red"),
                        il.configure(text=f"{err}")
                    ))
            
            # Check YouTube Cookies
            cookies_path = config.get("cookies_path", "")
            if cookies_path:
                import os
                if os.path.exists(cookies_path):
                    self.after(0, lambda: self.cookie_status_label.configure(text="✓ Local verified", text_color="green"))
                    self.after(0, lambda: self.cookie_info_label.configure(text="Cookies file present"))
                else:
                    self.after(0, lambda: self.cookie_status_label.configure(text="✗ File Not Found", text_color="red"))
                    self.after(0, lambda: self.cookie_info_label.configure(text="Path specified but missing"))
            else:
                self.after(0, lambda: self.cookie_status_label.configure(text="⚠ Not configured", text_color="orange"))
                self.after(0, lambda: self.cookie_info_label.configure(text="Setup in Settings (helps avoid 403)"))
            
            # Check Libraries
            from utils.helpers import get_app_dir, is_ytdlp_module_available
            from utils.dependency_manager import check_dependency
            
            app_dir = get_app_dir()
            
            # Check yt-dlp
            if is_ytdlp_module_available():
                try:
                    import yt_dlp
                    version = yt_dlp.version.__version__
                    self.after(0, lambda: self.ytdlp_status_label.configure(text="✓ Module", text_color="green"))
                    self.after(0, lambda: self.ytdlp_info_label.configure(text=f"v{version}"))
                except Exception as e:
                    self.after(0, lambda: self.ytdlp_status_label.configure(text="✗ Error", text_color="red"))
                    self.after(0, lambda: self.ytdlp_info_label.configure(text=f"{str(e)[:30]}"))
            else:
                ytdlp_path = get_ytdlp_path()
                try:
                    result = subprocess.run([ytdlp_path, "--version"], capture_output=True, text=True, timeout=5)
                    if result.returncode == 0:
                        version = result.stdout.strip()
                        self.after(0, lambda: self.ytdlp_status_label.configure(text="✓ Executable", text_color="green"))
                        self.after(0, lambda: self.ytdlp_info_label.configure(text=f"v{version}"))
                    else:
                        self.after(0, lambda: self.ytdlp_status_label.configure(text="✗ Error", text_color="red"))
                        self.after(0, lambda: self.ytdlp_info_label.configure(text="Failed to get version"))
                except FileNotFoundError:
                    self.after(0, lambda: self.ytdlp_status_label.configure(text="✗ Missing", text_color="red"))
                    self.after(0, lambda: self.ytdlp_info_label.configure(text="pip install yt-dlp"))
                except Exception as e:
                    self.after(0, lambda: self.ytdlp_status_label.configure(text="✗ Error", text_color="red"))
                    self.after(0, lambda: self.ytdlp_info_label.configure(text=f"{str(e)[:30]}"))
            
            # Check FFmpeg
            ffmpeg_installed = check_dependency("ffmpeg", app_dir)
            if ffmpeg_installed:
                ffmpeg_path = get_ffmpeg_path()
                try:
                    result = subprocess.run([ffmpeg_path, "-version"], capture_output=True, text=True, timeout=5)
                    if result.returncode == 0:
                        version_line = result.stdout.split('\n')[0]
                        version = version_line.split('version')[1].split()[0] if 'version' in version_line else "Unknown"
                        
                        import sys
                        from pathlib import Path
                        ffmpeg_dir = Path(ffmpeg_path).parent
                        if sys.platform == "win32":
                            has_ffmpeg = (ffmpeg_dir / "ffmpeg.exe").exists()
                            has_ffprobe = (ffmpeg_dir / "ffprobe.exe").exists()
                            has_ffplay = (ffmpeg_dir / "ffplay.exe").exists()
                        else:
                            has_ffmpeg = (ffmpeg_dir / "ffmpeg").exists()
                            has_ffprobe = (ffmpeg_dir / "ffprobe").exists()
                            has_ffplay = (ffmpeg_dir / "ffplay").exists()
                        
                        self.after(0, lambda: self.ffmpeg_exe_label.configure(
                            text=f"  {'✓' if has_ffmpeg else '✗'} ffmpeg", text_color="green" if has_ffmpeg else "red"
                        ))
                        self.after(0, lambda: self.ffprobe_exe_label.configure(
                            text=f"  {'✓' if has_ffprobe else '✗'} ffprobe", text_color="green" if has_ffprobe else "red"
                        ))
                        self.after(0, lambda: self.ffplay_exe_label.configure(
                            text=f"  {'✓' if has_ffplay else '✗'} ffplay (for preview)", text_color="green" if has_ffplay else "orange"
                        ))
                        
                        if has_ffmpeg and has_ffprobe and has_ffplay:
                            self.after(0, lambda: self.ffmpeg_status_label.configure(text="✓ Complete", text_color="green"))
                            self.after(0, lambda: self.ffmpeg_info_label.configure(text=f"v{version}"))
                        elif has_ffmpeg and has_ffprobe:
                            self.after(0, lambda: self.ffmpeg_status_label.configure(text="⚠ Incomplete", text_color="orange"))
                            self.after(0, lambda: self.ffmpeg_info_label.configure(text=f"v{version} (no ffplay)"))
                            self.after(0, lambda: self.ffmpeg_reinstall_btn.pack(fill="x", padx=10, pady=(5, 10)))
                        else:
                            self.after(0, lambda: self.ffmpeg_status_label.configure(text="⚠ Incomplete", text_color="orange"))
                            self.after(0, lambda: self.ffmpeg_info_label.configure(text=f"v{version} (missing files)"))
                            self.after(0, lambda: self.ffmpeg_reinstall_btn.pack(fill="x", padx=10, pady=(5, 10)))
                    else:
                        self.after(0, lambda: self.ffmpeg_status_label.configure(text="✗ Error", text_color="red"))
                        self.after(0, lambda: self.ffmpeg_info_label.configure(text="Failed to get version"))
                except Exception as e:
                    self.after(0, lambda: self.ffmpeg_status_label.configure(text="✗ Error", text_color="red"))
                    self.after(0, lambda: self.ffmpeg_info_label.configure(text=f"{str(e)[:30]}"))
            else:
                self.after(0, lambda: self.ffmpeg_status_label.configure(text="✗ Not found", text_color="orange"))
                self.after(0, lambda: self.ffmpeg_info_label.configure(text="Click to download"))
                self.after(0, lambda: self.ffmpeg_download_btn.pack(fill="x", padx=10, pady=(5, 10)))
        
        threading.Thread(target=check_status, daemon=True).start()
    
    def download_ffmpeg(self):
        """Download and setup FFmpeg"""
        if getattr(self, "downloading", False):
            return
        
        self.downloading = True
        self.ffmpeg_download_btn.configure(state="disabled", text="Downloading...")
        self.ffmpeg_reinstall_btn.configure(state="disabled", text="Downloading...")
        self.ffmpeg_download_btn.pack_forget()
        self.ffmpeg_reinstall_btn.pack_forget()
        self.ffmpeg_progress.pack(fill="x", padx=15, pady=(5, 5))
        self.ffmpeg_progress.set(0)
        self.ffmpeg_progress_label.pack(fill="x", padx=15, pady=(0, 15))
        self.ffmpeg_progress_label.configure(text="Preparing download...")
        
        def download():
            try:
                from utils.helpers import get_app_dir
                from utils.dependency_manager import setup_ffmpeg, get_ffmpeg_download_url
                
                app_dir = get_app_dir()
                url, filename = get_ffmpeg_download_url()
                
                if not url:
                    self.after(0, lambda: messagebox.showerror("Not Supported", 
                        "FFmpeg auto-download is not supported for your operating system.\n"
                        "Please install FFmpeg manually."))
                    self.after(0, self._reset_ffmpeg_ui)
                    self.downloading = False
                    return
                
                self.after(0, lambda: self.ffmpeg_progress_label.configure(text=f"Downloading from GitHub..."))
                
                def progress_callback(downloaded, total):
                    if total > 0:
                        progress = downloaded / total
                        mb_downloaded = downloaded / (1024 * 1024)
                        mb_total = total / (1024 * 1024)
                        self.after(0, lambda p=progress: self.ffmpeg_progress.set(p))
                        self.after(0, lambda d=mb_downloaded, t=mb_total, pr=progress: 
                            self.ffmpeg_progress_label.configure(
                                text=f"Downloading: {d:.1f} MB / {t:.1f} MB ({pr*100:.0f}%)"
                            ))
                
                success = setup_ffmpeg(app_dir, progress_callback)
                
                if success:
                    self.after(0, lambda: self.ffmpeg_progress_label.configure(text="✓ Download complete!"))
                    self.after(0, lambda: messagebox.showinfo("Success", 
                        "FFmpeg downloaded and installed successfully!\n\n"
                        "⚠️ Please restart the application to use FFmpeg properly."))
                    self.after(0, self.refresh_status)
                else:
                    self.after(0, lambda: messagebox.showerror("Download Failed", 
                        "Failed to download FFmpeg.\nPlease try again or download manually."))
                    self.after(0, self._reset_ffmpeg_ui)
                
            except Exception as e:
                import traceback
                error_detail = traceback.format_exc()
                self.after(0, lambda: messagebox.showerror("Download Error", f"An error occurred:\n\n{str(e)[:200]}"))
                self.after(0, self._reset_ffmpeg_ui)
            
            self.downloading = False
        
        threading.Thread(target=download, daemon=True).start()
        
    def _reset_ffmpeg_ui(self):
        """Reset FFmpeg download UI"""
        self.ffmpeg_download_btn.configure(state="normal", text="📥 Download FFmpeg")
        self.ffmpeg_reinstall_btn.configure(state="normal", text="🔄 Reinstall")
        self.ffmpeg_progress.pack_forget()
        self.ffmpeg_progress_label.pack_forget()

