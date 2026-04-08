"""
Dubbing Core Module for FreeDubing
Orchestrates the entire video dubbing pipeline.
"""

import os
import time
import json
from pathlib import Path

from config.config_manager import ConfigManager
from utils.logger import debug_log, get_session_logger, close_session_logger

# Import pipeline modules
from modules.downloader import Downloader
from modules.transcriber import Transcriber
from modules.translator import Translator
from modules.tts_engine import TTSEngine
from modules.merger import Merger

class DubbingCore:
    def __init__(self, update_callback=None, config_manager=None):
        self.update_callback = update_callback or (lambda state: None)
        self.config_manager = config_manager
        self.config = self.config_manager.config if self.config_manager else {}
        
        self.is_cancelled = False
        
        # Setup directories
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        
        self.output_dir = Path(self.config.get("output_dir", str(app_dir / "output")))
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.temp_base_dir = self.output_dir / ".temp"
        self.temp_base_dir.mkdir(exist_ok=True)

        # Clients
        self.phraser_client = None
        self.translator_client = None
        self.dubber_client = None

    def _update_state(self, message: str, progress: float = -1.0, is_error: bool = False, step: int = -1, is_done: bool = False, **kwargs):
        """Send state update to GUI"""
        state = {
            "message": message,
            "error": is_error,
            "done": is_done
        }
        if progress >= 0:
            state["progress"] = progress
        if step >= 0:
            state["step"] = step
            
        state.update(kwargs)
        self.update_callback(state)

    def cancel(self):
        """Cancel current process"""
        if not self.is_cancelled:
            self.is_cancelled = True
            self._update_state("Cancelling... Please wait.", is_error=True)

    def _check_cancelled(self):
        return self.is_cancelled

    def process_video(self, url: str, source_lang: str = "en", target_lang: str = "id"):
        """Run the full dubbing pipeline"""
        self.is_cancelled = False
        self._update_state("Initializing...", 0.0, step=1)
        
        # Load fresh config
        if self.config_manager:
            self.config = self.config_manager.config
            
        from utils.helpers import get_app_dir
        app_dir = get_app_dir()
        
        self.output_dir = Path(self.config.get("output_dir", str(app_dir / "output")))
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.temp_base_dir = self.output_dir / ".temp"
        self.temp_base_dir.mkdir(exist_ok=True)
        
        import hashlib
        cache_id = hashlib.md5(url.encode()).hexdigest()[:8]
        session_id = hashlib.md5(f"{url}_{time.time()}".encode()).hexdigest()[:8]
        
        session_dir = self.output_dir / f"session_{session_id}"
        session_dir.mkdir(exist_ok=True)
        
        use_cache = self.config.get("use_video_cache", True)
        if use_cache:
            temp_dir = self.temp_base_dir / cache_id
        else:
            temp_dir = self.temp_base_dir / session_id
        temp_dir.mkdir(exist_ok=True)
        
        logger_path = session_dir / "processing.log"
        logger = get_session_logger(session_id, logger_path)
        logger.info(f"Started dubbing session {session_id} for URL: {url}")
        
        def log_msg(msg):
            logger.info(msg)
            
        def prog_msg(msg, val):
            self._update_state(msg, val)
            
        try:
             # 0. Initialize Clients
             self._update_state("Loading AI Models...", 0.05, step=1)
             self._init_clients()
             # Resolve cookies path: prefer config, fallback to local file
             config_cookies = self.config.get("cookies_path", "")
             if config_cookies and Path(config_cookies).exists():
                 cookies_path = config_cookies
             elif Path("cookies.txt").exists():
                 cookies_path = str(Path("cookies.txt").absolute())
             else:
                 cookies_path = None
             if self.config_manager:
                 self.config = self.config_manager.load()
             
             # Step 1: Download
             self._update_state("1. Downloading Video & Subtitles", 0.1, step=2)
             downloader = Downloader(temp_dir, source_lang, log_callback=log_msg, progress_callback=prog_msg, cancel_check=self._check_cancelled)
             
             # Always try to download subtitles first; fall back to AI STT only if no subs found
             downloader.subtitle_lang = source_lang
             
             video_path, srt_path, video_info = downloader.download(url, cookies_path)
             if not video_path or not os.path.exists(video_path):
                 raise Exception("Video download failed.")
                 
             # Step 2: Transcribe / Parse
             self._update_state("2. Extracting Transcripts", 0.3, step=3)
             
             ai_providers = self.config.get("ai_providers", {})
             whisper_model = ai_providers.get("phraser", {}).get("model", "whisper-1")
             transcriber = Transcriber(self.phraser_client, whisper_model, log_msg, prog_msg, self._check_cancelled)
             
             segments = []
             if srt_path and os.path.exists(srt_path):
                 log_msg("Found subtitle file, parsing SRT...")
                 segments = transcriber.parse_srt(srt_path)
                 
             if not segments:
                 log_msg("Subtitles not available or parsing failed. Falling back to AI Transcription (STT).")
                 segments = transcriber.transcribe_video(video_path, source_lang)
                 
             if not segments:
                  raise Exception("Failed to generate transcript segments. Audio may be silent.")
                  
             # Save source transcript
             source_transcript_path = session_dir / "transcript_source.json"
             with open(source_transcript_path, "w", encoding="utf-8") as f:
                 json.dump(segments, f, ensure_ascii=False, indent=2)

             # Step 3: Translation
             self._update_state("3. Translating Content", 0.4, step=4)
             target_model = ai_providers.get("translator", {}).get("model", "gpt-4o")
             translator = Translator(
                 translator_client=self.translator_client,
                 model=target_model,
                 log_callback=log_msg,
                 progress_callback=prog_msg,
                 cancel_check=self._check_cancelled,
                 system_prompt=self.config.get("system_prompt"),
                 temperature=self.config.get("temperature")
             )
             
             translated_segments = translator.translate_segments(segments, source_lang, target_lang)
             
             if not translated_segments:
                  raise Exception("Failed to translate segments.")
                  
             # Save translated transcript
             target_transcript_path = session_dir / "transcript_target.json"
             with open(target_transcript_path, "w", encoding="utf-8") as f:
                 json.dump(translated_segments, f, ensure_ascii=False, indent=2)

             # Step 4: TTS Generation
             self._update_state("4. Generating Dubbing Audio", 0.6, step=5)
             tts_model = ai_providers.get("dubber", {}).get("model", "tts-1")
             tts_engine = TTSEngine(self.dubber_client, tts_model, log_msg, prog_msg, self._check_cancelled)
             
             dubbed_audio_path = tts_engine.generate_dubbing_track(translated_segments, video_path, temp_dir, target_lang)
             
             if not dubbed_audio_path or not os.path.exists(dubbed_audio_path):
                 raise Exception("Failed to generate complete dubbing audio track.")

             # Step 5: Merge
             self._update_state("5. Merging Video and Audio", 0.9, step=6)
             merger = Merger(log_msg, prog_msg, self._check_cancelled)
             
             # Save outputs in session folder
             safe_title = "".join([c for c in video_info.get("title", f"video_{session_id}") if c.isalpha() or c.isdigit() or c in " _-"]).strip()
             final_video_name = f"{safe_title}_{target_lang.upper()}_Dub.mp4".replace(" ", "_")
             final_output_path = str(session_dir / final_video_name)
             
             final_path = merger.merge_dubbed_audio(video_path, dubbed_audio_path, final_output_path)

             # Save final audio separately too as a bonus
             import shutil
             shutil.copy2(dubbed_audio_path, str(session_dir / "dubbed_audio.mp3"))

             self._update_state(f"Success! Video saved to {final_output_path}", 1.0, is_done=True, step=6, session_id=session_id)
             
             # Cleanup specific temp files (Keep source video in temp maybe for debugging, but clean up the rest)
             if self.config.get("auto_cleanup", True):
                 import glob
                 try:
                     for f in glob.glob(str(temp_dir / "*.mp3")): os.remove(f)
                     for f in glob.glob(str(temp_dir / "*.txt")): os.remove(f)
                     os.rmdir(temp_dir)
                 except Exception as e:
                     log_msg(f"Wait, cleanup error: {e}")
             else:
                 log_msg("Auto cleanup is disabled. Temporary files preserved.")

        except Exception as e:
             if self.is_cancelled:
                  log_msg(f"Process cancelled by user.")
                  self._update_state("Cancelled by user.", is_error=True)
             else:
                  import traceback
                  log_msg(f"Error during processing: {e}\n{traceback.format_exc()}")
                  self._update_state(f"Error: {e}", is_error=True)
        finally:
             close_session_logger(session_id)
             

    def _init_clients(self):
        """Initialize appropriate clients based on config roles"""
        
        # 1. Caption Client
        self.phraser_client = self._create_client("phraser")
        
        # 2. Translator Client
        self.translator_client = self._create_client("translator")
        
        # 3. TTS Client (Dubber)
        self.dubber_client = self._create_client("dubber")
        
    def _create_client(self, role_id: str):
        """Creates an OpenAI-compatible client for most providers based on role config"""
        provider_config = self.config.get("ai_providers", {}).get(role_id, {})
        api_key = provider_config.get("api_key", "")
        base_url = provider_config.get("base_url", "https://api.openai.com/v1")
        
        class DummyClient:
             def __init__(self, key, url):
                 self.api_key = key
                 self.base_url = url
             def __getattr__(self, name):
                 raise Exception(f"API Key for role '{role_id}' is missing! Please configure it in Settings.")
                 
        # If no key, return dummy that will fail gracefully later if used
        if not api_key:
             return DummyClient(None, base_url)
             
        # For Gemini we return dummy and Translator/TTS modules instantiate 'google-genai' internally
        # We detect Gemini by checking the base URL
        if "generativelanguage.googleapis.com" in str(base_url):
             return DummyClient(api_key, base_url)
             
        try:
             # Standard OpenAI compatible SDK
             from openai import OpenAI
             client = OpenAI(
                 api_key=api_key,
                 base_url=base_url if base_url else None
             )
             return client
        except ImportError:
             raise Exception("OpenAI library not installed. Please run: pip install openai")
