import os
from pathlib import Path
import customtkinter as ctk
import platform
import subprocess

class ResultsPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.session_id = None
        self.setup_ui()
        
    def setup_ui(self):
        self.container = ctk.CTkFrame(self)
        self.container.place(relx=0.5, rely=0.5, anchor="center")
        
        self.title_lbl = ctk.CTkLabel(self.container, text="Dubbing Complete!", font=ctk.CTkFont(size=24, weight="bold"), text_color="#4CAF50")
        self.title_lbl.pack(pady=(30, 10), padx=40)
        
        self.path_lbl = ctk.CTkLabel(self.container, text="Output saved to: ...", font=ctk.CTkFont(size=12))
        self.path_lbl.pack(pady=(0, 30), padx=40)
        
        self.open_btn = ctk.CTkButton(
            self.container, 
            text="Open Folder", 
            font=ctk.CTkFont(size=16, weight="bold"),
            height=40,
            command=self.open_output
        )
        self.open_btn.pack(pady=(0, 20), padx=40, fill="x")
        
        self.home_btn = ctk.CTkButton(
            self.container, 
            text="Back to Home", 
            font=ctk.CTkFont(size=14),
            fg_color="transparent",
            border_width=1,
            text_color=("gray10", "gray90"),
            height=40,
            command=lambda: self.controller.navigate_to("home")
        )
        self.home_btn.pack(pady=(0, 30), padx=40, fill="x")
        
    def load_session(self, session_id):
        self.session_id = session_id
        
        output_dir = Path(self.controller.config.get("output_dir", "./output"))
        self.session_dir = output_dir / f"session_{session_id}"
        
        path_str = str(self.session_dir)
        if len(path_str) > 50:
             path_str = "..." + path_str[-47:]
             
        self.path_lbl.configure(text=f"Saved to: {path_str}")
        
    def open_output(self):
        if not hasattr(self, 'session_dir') or not self.session_dir.exists():
            return
            
        path = str(self.session_dir)
        
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
