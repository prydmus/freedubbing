import customtkinter as ctk

class ProcessingPage(ctk.CTkFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self.setup_ui()
        
    def setup_ui(self):
        container = ctk.CTkFrame(self)
        container.place(relx=0.5, rely=0.5, anchor="center")
        
        self.status_lbl = ctk.CTkLabel(container, text="Initializing...", font=ctk.CTkFont(size=20, weight="bold"))
        self.status_lbl.pack(pady=(30, 10), padx=40)
        
        self.progress_bar = ctk.CTkProgressBar(container, width=500, height=15)
        self.progress_bar.set(0)
        self.progress_bar.pack(pady=20, padx=40)
        
        self.detail_lbl = ctk.CTkLabel(container, text="Waiting to start...", font=ctk.CTkFont(size=14))
        self.detail_lbl.pack(pady=(0, 30), padx=40)
        
        self.cancel_btn = ctk.CTkButton(container, text="Cancel Processing", fg_color="#d32f2f", hover_color="#b71c1c", command=self.controller.cancel_processing)
        self.cancel_btn.pack(pady=(0, 30), padx=40)
        
    def reset(self):
        self.progress_bar.set(0)
        self.status_lbl.configure(text="Starting Dubbing Pipeline...", text_color=("gray10", "gray90"))
        self.detail_lbl.configure(text="")
        
    def update_state(self, state: dict):
        if "message" in state:
            msg = state["message"]
            if state.get("error", False):
                self.status_lbl.configure(text="Error Occurred", text_color="#ff5252")
                self.detail_lbl.configure(text=msg)
            elif state.get("done", False):
                self.status_lbl.configure(text="Dubbing Complete!", text_color="#43a047")
                self.detail_lbl.configure(text=msg)
                self.progress_bar.set(1.0)
            else:
                 # Check if msg looks like a major step "1. Downloading..."
                 if msg and msg[0].isdigit() and ". " in msg[:4]:
                     self.status_lbl.configure(text=msg)
                 else:
                     self.detail_lbl.configure(text=msg)
                     
        if "progress" in state and state["progress"] >= 0:
            self.progress_bar.set(state["progress"])
