"""
Configuration manager for FreeDubing
"""

import json
import uuid
from pathlib import Path


class ConfigManager:
    """Manages application configuration"""
    
    def __init__(self, config_file: Path, output_dir: Path):
        self.config_file = config_file
        self.output_dir = output_dir
        self.config = self.load()
    
    def load(self):
        """Load configuration from file"""
        if self.config_file.exists():
            with open(self.config_file, "r") as f:
                config = json.load(f)
                
                # --- Ensure all required keys exist with defaults ---
                
                if "system_prompt" not in config:
                    config["system_prompt"] = self._get_default_prompt()

                if "temperature" not in config:
                    config["temperature"] = 1.0

                if "watermark" not in config:
                    config["watermark"] = {
                        "enabled": False,
                        "image_path": "",
                        "position_x": 0.85,
                        "position_y": 0.05,
                        "opacity": 0.8,
                        "scale": 0.15
                    }

                if "installation_id" not in config:
                    config["installation_id"] = str(uuid.uuid4())
                    self.save_config(config)
                
                if "ai_providers" not in config:
                    config["ai_providers"] = self._get_default_ai_providers()
                    self.save_config(config)
                
                if "gpu_acceleration" not in config:
                    config["gpu_acceleration"] = {"enabled": False}
                
                if "cookies_path" not in config:
                    config["cookies_path"] = ""
                
                if "use_video_cache" not in config:
                    config["use_video_cache"] = True

                if "auto_cleanup" not in config:
                    config["auto_cleanup"] = True
                
                # --- Clean up legacy keys from old "FreeDubing" config ---
                legacy_keys = [
                    "api_key", "base_url", "model", "tts_model",
                    "face_tracking_mode", "mediapipe_settings", "repliz",
                    "output_path",  # old name, now "output_dir"
                ]
                changed = False
                for key in legacy_keys:
                    if key in config:
                        # Migrate output_path → output_dir if needed
                        if key == "output_path" and "output_dir" not in config:
                            config["output_dir"] = config["output_path"]
                        del config[key]
                        changed = True
                
                # Clean up legacy ai_provider keys
                ai_providers = config.get("ai_providers", {})
                legacy_provider_keys = ["highlight_finder", "youtube_title_maker"]
                for key in legacy_provider_keys:
                    if key in ai_providers:
                        del ai_providers[key]
                        changed = True
                
                if changed:
                    self.save_config(config)
                
                return config
        
        # --- Create fresh default config ---
        config = {
            "temperature": 1.0,
            "output_dir": str(self.output_dir),
            "system_prompt": self._get_default_prompt(),
            "installation_id": str(uuid.uuid4()),
            "ai_providers": self._get_default_ai_providers(),
            "watermark": {
                "enabled": False,
                "image_path": "",
                "position_x": 0.85,
                "position_y": 0.05,
                "opacity": 0.8,
                "scale": 0.15
            },
            "gpu_acceleration": {"enabled": False},
            "cookies_path": "",
            "use_video_cache": True,
            "auto_cleanup": True
        }
        self.save_config(config)
        return config
    
    def _get_default_ai_providers(self):
        """Get default AI provider configuration"""
        return {
            "translator": {
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "model": "gpt-4o"
            },
            "phraser": {
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "model": "whisper-1"
            },
            "dubber": {
                "base_url": "https://api.openai.com/v1",
                "api_key": "",
                "model": "tts-1"
            }
        }
    
    def _get_default_prompt(self):
        return "You are an AI assistant that translates text to Indonesian accurately, matching the format and line numbers."

    def save(self):
        """Save configuration to file"""
        self.save_config(self.config)
    
    def save_config(self, config):
        """Save configuration dict to file"""
        with open(self.config_file, "w") as f:
            json.dump(config, f, indent=2)
    
    def get(self, key, default=None):
        """Get configuration value"""
        return self.config.get(key, default)
    
    def set(self, key, value):
        """Set configuration value and save"""
        self.config[key] = value
        self.save()
