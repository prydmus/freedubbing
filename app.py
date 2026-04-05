import sys
import os
from pathlib import Path
import threading
import customtkinter as ctk
from tkinter import messagebox

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.config_manager import ConfigManager
from dubbing_core import DubbingCore
from utils.logger import setup_logger, debug_log
from utils.dependency_manager import check_dependency
from utils.helpers import get_app_dir

# --- Pages ---
from pages.home_page import HomePage
from pages.settings_page import SettingsPage
from pages.processing_page import ProcessingPage
from pages.results_page import ResultsPage
from pages.status_pages import APIStatusPage


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        # Set theme and appearance
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Window configuration
        self.title("FreeDubbing - Automated Video Translator & Dubbing")
        
        window_width = 740
        window_height = 550
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        
        x = (screen_width / 2) - (window_width / 2)
        y = (screen_height / 2) - (window_height / 2)
        
        self.geometry(f"{window_width}x{window_height}+{int(x)}+{int(y)}")
        self.minsize(660, 480)

        # Core logic initialization
        import os
        from pathlib import Path
        
        app_dir = get_app_dir()
        config_path = app_dir / "config.json"
        
        if os.name == 'nt':
            output_dir = Path.home() / "Videos" / "FreeDubing"
        else:
            output_dir = Path.home() / "Movies" / "FreeDubing"
            
        output_dir.mkdir(parents=True, exist_ok=True)
        
        self.config_manager = ConfigManager(config_path, output_dir)
        self.config = self.config_manager.config
        
        # UI State variables
        self.current_page = None
        self.pages = {}
        self.session_id = None
        self.video_url = ""
        self.source_lang = "en"
        self.target_lang = "id"
        
        # Dubbing Core Instance
        self.core = DubbingCore(update_callback=self.handle_core_update)
        
        # Layout container
        self.container = ctk.CTkFrame(self)
        self.container.pack(fill="both", expand=True)

        self.setup_sidebar()
        self.setup_pages()
        
        # Start at home page
        self.navigate_to("home")
        
        # Accessibility: keyboard scroll bindings (for broken mouse wheel)
        self.bind_all("<Up>", lambda e: self._keyboard_scroll(-3))
        self.bind_all("<Down>", lambda e: self._keyboard_scroll(3))
        self.bind_all("<Prior>", lambda e: self._keyboard_scroll(-15))  # Page Up
        self.bind_all("<Next>", lambda e: self._keyboard_scroll(15))    # Page Down
        
        # Check dependencies in background
        self.after(1000, self.check_dependencies)

    @staticmethod
    def enable_accessible_scroll(scroll_frame):
        """Enable drag-to-scroll and wide scrollbar on a CTkScrollableFrame.
        Call this after building the frame's content.
        Pages should call: App.enable_accessible_scroll(my_scrollable_frame)
        """
        # 1. Widen the scrollbar for easier grabbing
        try:
            scroll_frame._scrollbar.configure(width=20)
        except Exception:
            pass
        
        # 2. Enable click-and-drag scrolling on the canvas
        canvas = getattr(scroll_frame, '_parent_canvas', None)
        if canvas:
            drag_data = {"y": 0, "dragging": False}
            
            def on_press(event):
                drag_data["y"] = event.y
                drag_data["dragging"] = True
                canvas.config(cursor="fleur")  # move cursor
            
            def on_drag(event):
                if not drag_data["dragging"]:
                    return
                dy = drag_data["y"] - event.y
                drag_data["y"] = event.y
                canvas.yview_scroll(int(dy / 3), "units")
            
            def on_release(event):
                drag_data["dragging"] = False
                canvas.config(cursor="")
            
            canvas.bind("<ButtonPress-1>", on_press, add="+")
            canvas.bind("<B1-Motion>", on_drag, add="+")
            canvas.bind("<ButtonRelease-1>", on_release, add="+")

    def _keyboard_scroll(self, amount):
        """Scroll the currently visible CTkScrollableFrame using keyboard."""
        # Find the active scrollable frame in the current page
        if self.current_page and hasattr(self.current_page, 'winfo_children'):
            canvas = self._find_visible_canvas(self.current_page)
            if canvas:
                try:
                    canvas.yview_scroll(amount, "units")
                except Exception:
                    pass

    def _find_visible_canvas(self, widget):
        """Recursively find the first visible Canvas (from a CTkScrollableFrame) in the widget tree."""
        if hasattr(widget, '_parent_canvas') and widget.winfo_ismapped():
            return widget._parent_canvas
        for child in widget.winfo_children():
            result = self._find_visible_canvas(child)
            if result:
                return result
        return None

    def setup_sidebar(self):
        """Create the horizontal navigation bar"""
        self.navbar = ctk.CTkFrame(self.container, height=56, corner_radius=0)
        self.navbar.pack(side="top", fill="x")
        self.navbar.pack_propagate(False)

        # App Logo/Title (left side)
        self.brand_frame = ctk.CTkFrame(self.navbar, fg_color="transparent")
        self.brand_frame.pack(side="left", padx=(16, 0))

        title_lbl = ctk.CTkLabel(self.brand_frame, text="FreeDubbing", font=ctk.CTkFont(size=20, weight="bold"))
        title_lbl.pack(side="left", padx=(0, 6))
        
        version_lbl = ctk.CTkLabel(self.brand_frame, text="v0.1.a", font=ctk.CTkFont(size=11), text_color="gray")
        version_lbl.pack(side="left", pady=(4, 0))

        # Separator
        self.nav_sep = ctk.CTkFrame(self.navbar, width=1, fg_color=("gray70", "gray40"))
        self.nav_sep.pack(side="left", fill="y", padx=16, pady=12)

        # Nav Buttons placeholder (can be extended later)
        self.nav_buttons = {}

        # Dark/Light mode toggle (right side)
        self.is_dark_mode = True
        theme_frame = ctk.CTkFrame(self.navbar, fg_color="transparent")
        theme_frame.pack(side="right", padx=(0, 16))
        
        self.theme_btn = ctk.CTkButton(
            theme_frame,
            text="🌙",
            width=36,
            height=24,
            corner_radius=8,
            font=ctk.CTkFont(size=16),
            fg_color="transparent",
            hover_color=("gray70", "gray30"),
            text_color=("gray10", "gray90"),
            command=self.toggle_theme
        )
        self.theme_btn.pack()
        self.theme_mode_label = ctk.CTkLabel(
            theme_frame, text="Dark", font=ctk.CTkFont(size=9), text_color="gray"
        )
        self.theme_mode_label.pack()

    def setup_pages(self):
        """Initialize all functional pages"""
        self.main_area = ctk.CTkFrame(self.container, corner_radius=0, fg_color="transparent")
        self.main_area.pack(fill="both", expand=True)
        
        # Instantiate pages passing reference to self as the controller
        self.pages["home"] = HomePage(self.main_area, self)
        self.pages["settings"] = SettingsPage(self.main_area, self)
        self.pages["processing"] = ProcessingPage(self.main_area, self)
        self.pages["results"] = ResultsPage(self.main_area, self)
        self.pages["status"] = APIStatusPage(
            self.main_area, 
            get_client_callback=lambda: None,
            get_config_callback=lambda: self.config,
            get_youtube_status_callback=lambda: (False, None),
            on_back_callback=lambda: self.navigate_to("home")
        )
        
        for name, page in self.pages.items():
            page.grid(row=0, column=0, sticky="nsew")
            self.main_area.grid_rowconfigure(0, weight=1)
            self.main_area.grid_columnconfigure(0, weight=1)

    def navigate_to(self, page_name):
        """Switch to a specific page"""
        if self.current_page == page_name:
            return
            
        # Update button styles
        for name, btn in self.nav_buttons.items():
            if name == page_name:
                btn.configure(fg_color=("gray75", "gray25"))
            else:
                btn.configure(fg_color="transparent")

        # UI Transitions for Settings Tab Bar
        if page_name == "settings":
            self.brand_frame.pack_forget()
            self.nav_sep.pack_forget()
            if "settings" in self.pages and hasattr(self.pages["settings"], "mount_header"):
                self.pages["settings"].mount_header()
        else:
            if self.current_page == "settings":
                if "settings" in self.pages and hasattr(self.pages["settings"], "unmount_header"):
                    self.pages["settings"].unmount_header()
            self.brand_frame.pack(side="left", padx=(16, 0))
            self.nav_sep.pack(side="left", fill="y", padx=16, pady=12)
                
        # Show page
        if page_name in self.pages:
            self.pages[page_name].tkraise()
            self.current_page = page_name

    def start_dubbing(self, url, source_lang, target_lang):
        """Triggered from HomePage"""
        self.video_url = url
        self.source_lang = source_lang
        self.target_lang = target_lang
        
        self.navigate_to("processing")
        self.pages["processing"].reset()
        
        self.process_thread = threading.Thread(
            target=self.core.process_video,
            args=(self.video_url, self.source_lang, self.target_lang),
            daemon=True
        )
        self.process_thread.start()

    def handle_core_update(self, state):
        """Callback from DubbingCore to update UI - marshals to main thread"""
        self.after(0, lambda: self._update_ui_state(state))
        
    def _update_ui_state(self, state):
        """Update ProcessingPage with latest state"""
        if self.current_page == "processing":
            self.pages["processing"].update_state(state)
            
        if state.get("done", False):
            session_id = state.get("session_id")
            if session_id:
                self.pages["results"].load_session(session_id)
            self.after(1500, lambda: self.navigate_to("results"))

    def cancel_processing(self):
        """Cancel the current dubbing process"""
        self.core.cancel()

    def check_dependencies(self):
        """Run FFmpeg check"""
        if not check_dependency("ffmpeg", get_app_dir()):
            messagebox.showwarning("Warning", "FFmpeg not configured. Please download and install FFmpeg.")

    def toggle_theme(self):
        """Toggle between dark and light mode"""
        self.is_dark_mode = not self.is_dark_mode
        if self.is_dark_mode:
            ctk.set_appearance_mode("dark")
            self.theme_btn.configure(text="🌙")
            self.theme_mode_label.configure(text="Dark")
        else:
            ctk.set_appearance_mode("light")
            self.theme_btn.configure(text="☀️")
            self.theme_mode_label.configure(text="Light")

if __name__ == "__main__":
    setup_logger()
    app = App()
    app.mainloop()
