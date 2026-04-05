"""
AI Provider Card Component - Collapsible card with solid grey background,
Load Models and Validate+Save functionality.
"""

import threading
import customtkinter as ctk
from tkinter import messagebox


class AIProviderCard(ctk.CTkFrame):
    """Collapsible card for AI provider configuration with solid background"""
    
    def __init__(self, parent, title, description, provider_key, config, on_validate_callback):
        # Solid non-transparent grey background
        # Light: #E5E7EB (gray200), Dark: #2D2D35
        super().__init__(parent, fg_color=("#E5E7EB", "#2D2D35"), corner_radius=10,
                         border_width=1, border_color=("#D1D5DB", "#3F3F46"))
        
        self.card_title = title
        self.description = description
        self.provider_key = provider_key
        self.config = config
        self.on_validate = on_validate_callback
        self.is_expanded = False
        
        self.create_ui()
        self.load_config()
    
    def create_ui(self):
        """Create the card UI"""
        # Header (always visible)
        self.header = ctk.CTkFrame(self, fg_color="transparent", cursor="hand2")
        self.header.pack(fill="x", padx=15, pady=12)
        self.header.bind("<Button-1>", lambda e: self.toggle_expand())
        
        # Left: Icon + Title + Model Name
        self.left_frame = ctk.CTkFrame(self.header, fg_color="transparent")
        self.left_frame.pack(side="left", fill="x", expand=True)
        self.left_frame.bind("<Button-1>", lambda e: self.toggle_expand())
        
        self.title_label = ctk.CTkLabel(self.left_frame, text=self.card_title, 
            font=ctk.CTkFont(size=14, weight="bold"), anchor="w")
        self.title_label.pack(side="left")
        self.title_label.bind("<Button-1>", lambda e: self.toggle_expand())
        
        self.model_label = ctk.CTkLabel(self.left_frame, text="", 
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w")
        self.model_label.pack(side="left", padx=(10, 0))
        self.model_label.bind("<Button-1>", lambda e: self.toggle_expand())
        
        # Right: Status + Expand Icon
        self.right_frame = ctk.CTkFrame(self.header, fg_color="transparent")
        self.right_frame.pack(side="right")
        self.right_frame.bind("<Button-1>", lambda e: self.toggle_expand())
        
        self.status_label = ctk.CTkLabel(self.right_frame, text="🚫 Not configured", 
            font=ctk.CTkFont(size=10), text_color="#E53E3E", anchor="e")
        self.status_label.pack(side="left", padx=(0, 10))
        self.status_label.bind("<Button-1>", lambda e: self.toggle_expand())
        
        self.expand_icon = ctk.CTkLabel(self.right_frame, text="▼", 
            font=ctk.CTkFont(size=16), text_color="gray")
        self.expand_icon.pack(side="right")
        self.expand_icon.bind("<Button-1>", lambda e: self.toggle_expand())
        
        # --- Collapsible Content ---
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        # Hidden by default
        
        # Description
        desc_label = ctk.CTkLabel(self.content_frame, text=self.description, 
            font=ctk.CTkFont(size=11), text_color="gray", anchor="w")
        desc_label.pack(fill="x", padx=15, pady=(0, 10))
        
        # API Base URL
        url_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        url_frame.pack(fill="x", padx=15, pady=(0, 8))
        ctk.CTkLabel(url_frame, text="API Base URL", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x")
        self.url_entry = ctk.CTkEntry(url_frame, height=35, 
            placeholder_text="https://api.openai.com/v1")
        self.url_entry.pack(fill="x", pady=(4, 0))
        
        # API Key
        key_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        key_frame.pack(fill="x", padx=15, pady=(0, 8))
        ctk.CTkLabel(key_frame, text="API Key", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x")
        key_row = ctk.CTkFrame(key_frame, fg_color="transparent")
        key_row.pack(fill="x", pady=(4, 0))
        self.key_entry = ctk.CTkEntry(key_row, height=35, show="*", placeholder_text="sk-...")
        self.key_entry.pack(side="left", fill="x", expand=True)
        self.key_toggle_btn = ctk.CTkButton(key_row, text="👁", width=35, height=35,
            fg_color=("gray80", "gray25"), hover_color=("gray70", "gray35"), text_color=("black", "white"),
            command=self.toggle_api_key_visibility)
        self.key_toggle_btn.pack(side="right", padx=(5, 0))
        
        # Model
        model_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        model_frame.pack(fill="x", padx=15, pady=(0, 15))
        ctk.CTkLabel(model_frame, text="Model", font=ctk.CTkFont(size=11, weight="bold"), 
            anchor="w").pack(fill="x")
        model_row = ctk.CTkFrame(model_frame, fg_color="transparent")
        model_row.pack(fill="x", pady=(4, 0))
        self.model_combo = ctk.CTkComboBox(model_row, height=35, values=[])
        self.model_combo.pack(side="left", fill="x", expand=True)
        self.load_btn = ctk.CTkButton(model_row, text="🔄 Load", width=80, height=35,
            fg_color=("gray80", "gray25"), hover_color=("gray70", "gray35"), text_color=("black", "white"),
            command=self.load_models)
        self.load_btn.pack(side="left", padx=(5, 0))
        self.validate_btn = ctk.CTkButton(model_row, text="✅ Validate", width=100, height=35,
            fg_color=("#3B8ED0", "#1F6AA5"), command=self.validate_and_save)
        self.validate_btn.pack(side="left", padx=(5, 0))
    
    def toggle_expand(self):
        """Toggle expand/collapse with visual feedback"""
        self.is_expanded = not self.is_expanded
        if self.is_expanded:
            self.content_frame.pack(fill="x", pady=(0, 10))
            self.expand_icon.configure(text="▲")
        else:
            self.content_frame.pack_forget()
            self.expand_icon.configure(text="▼")
            
    def load_config(self):
        """Load configuration into UI components"""
        providers = self.config.get("ai_providers", {})
        provider = providers.get(self.provider_key, {})
        
        url = provider.get("base_url", "https://api.openai.com/v1")
        api_key = provider.get("api_key", "")
        model = provider.get("model", "")
        
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, url)
        self.key_entry.delete(0, "end")
        self.key_entry.insert(0, api_key)
        self.model_combo.set(model)
        self.model_label.configure(text=f"({model})" if model else "")
        
        self._update_status(api_key, model)
        
    def _update_status(self, api_key=None, model=None, is_error=False, error_msg=None):
        """Update status label in header"""
        # If not provided, pull from current UI state
        if api_key is None:
            api_key = self.key_entry.get().strip()
        if model is None:
            model = self.model_combo.get().strip()
            
        if is_error:
            # Yellow/Orange for connection errors
            self.status_label.configure(text="⚠️ Error", text_color="#FFB020")
        elif api_key and model:
            # Green for successful configuration
            self.status_label.configure(text="✅ Configured", text_color="#27ae60")
        else:
            # Red for missing configuration
            self.status_label.configure(text="🚫 Not configured", text_color="#E53E3E")

    def get_config(self):
        return {
            "base_url": self.url_entry.get().strip() or "https://api.openai.com/v1",
            "api_key": self.key_entry.get().strip(),
            "model": self.model_combo.get().strip()
        }

    def load_models(self):
        """Fetch models list from API in background"""
        config = self.get_config()
        if not config["api_key"]:
            messagebox.showerror("Error", "API Key is required to load models")
            return
            
        self.load_btn.configure(state="disabled", text="...")
        def do_load():
            try:
                from openai import OpenAI
                client = OpenAI(api_key=config["api_key"], base_url=config["base_url"])
                models = sorted([m.id for m in client.models.list().data])
                self.after(0, lambda: self._on_models_loaded(models))
            except Exception as e:
                error_msg = str(e)
                self.after(0, lambda: self._on_models_error(error_msg))
        threading.Thread(target=do_load, daemon=True).start()

    def _on_models_loaded(self, models):
        self.load_btn.configure(state="normal", text="🔄 Load")
        if models:
            self.model_combo.configure(values=models)
            messagebox.showinfo("Success", f"Loaded {len(models)} models")
        else:
            messagebox.showwarning("Warning", "No models found")

    def _on_models_error(self, error):
        self.load_btn.configure(state="normal", text="🔄 Load")
        messagebox.showerror("Error", f"Failed to load models:\n{error}")

    def validate_and_save(self):
        """Validate connectivity and save config"""
        config = self.get_config()
        if not config["api_key"] or not config["model"]:
            self._update_status(config["api_key"], config["model"], is_error=True)
            messagebox.showerror("Error", "API Key and Model are required")
            return
            
        # Test connection before saving
        self.validate_btn.configure(state="disabled", text="Checking...")
        def do_validate():
            try:
                from openai import OpenAI
                client = OpenAI(api_key=config["api_key"], base_url=config["base_url"])
                client.models.list()
                self.after(0, lambda: self._on_validate_success(config))
            except Exception as e:
                self.after(0, lambda: self._on_validate_error(str(e)))
        threading.Thread(target=do_validate, daemon=True).start()

    def _on_validate_success(self, config):
        self.validate_btn.configure(state="normal", text="✅ Validate")
        self._update_status() # Now correctly re-checks UI fields
        
        # Save config only after validation passes
        self.on_validate(self.provider_key, config)
        self.model_label.configure(text=f"({config['model']})")
        
        messagebox.showinfo("Success", "API connection valid and config saved!")

    def _on_validate_error(self, error):
        self.validate_btn.configure(state="normal", text="✅ Validate")
        self._update_status(is_error=True)
        messagebox.showerror("Error", f"API connection failed:\n{error}")

    def toggle_api_key_visibility(self):
        if self.key_entry.cget("show") == "*":
            self.key_entry.configure(show="")
            self.key_toggle_btn.configure(text="🔒")
        else:
            self.key_entry.configure(show="*")
            self.key_toggle_btn.configure(text="👁")
