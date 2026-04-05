"""
Transcriber Module for FreeDubing
Handles parsing SRT subtitles or transcribing audio using Whisper API.
"""

import os
import re
import tempfile
import subprocess
import time
import requests
from utils.logger import debug_log
from utils.helpers import get_ffmpeg_path

from utils.constants import SUBPROCESS_FLAGS


class Transcriber:
    def __init__(self, phraser_client, whisper_model="whisper-1", log_callback=None, progress_callback=None, cancel_check=None):
        self.phraser_client = phraser_client
        self.whisper_model = whisper_model
        self.log = log_callback or print
        self.set_progress = progress_callback or (lambda s, p: None)
        self.is_cancelled = cancel_check or (lambda: False)
        self.ffmpeg_path = get_ffmpeg_path()

    def parse_srt(self, srt_path: str) -> list:
        """Parse SRT file into a list of segments: [{'start': float, 'end': float, 'text': str}]"""
        if not srt_path or not os.path.exists(srt_path):
            return []

        def srt_time_to_seconds(time_str):
            time_str = time_str.replace(',', '.')
            parts = time_str.split(':')
            if len(parts) == 3:
                h, m, s = parts
                return int(h) * 3600 + int(m) * 60 + float(s)
            elif len(parts) == 2:
                m, s = parts
                return int(m) * 60 + float(s)
            return float(time_str)

        segments = []
        try:
            with open(srt_path, 'r', encoding='utf-8') as f:
                content = f.read()

            blocks = re.split(r'\n\s*\n', content.strip())
            for block in blocks:
                lines = block.split('\n')
                if len(lines) >= 3:
                    time_line = lines[1]
                    text_lines = lines[2:]
                    
                    # Remove HTML tags (like <c> formatting from YouTube auto-subs)
                    text = ' '.join(text_lines)
                    text = re.sub(r'<[^>]+>', '', text).strip()
                    
                    if text and '-->' in time_line:
                        start_str, end_str = time_line.split('-->')
                        start_time = srt_time_to_seconds(start_str.strip())
                        end_time = srt_time_to_seconds(end_str.strip())
                        
                        segments.append({
                            "start": start_time,
                            "end": end_time,
                            "text": text
                        })
            
            self.log(f"  ✓ Parsed {len(segments)} segments from SRT")
            return segments
            
        except Exception as e:
            self.log(f"  ✗ Error parsing SRT: {e}")
            return []

    def transcribe_video(self, video_path: str, source_lang: str = "en") -> list:
        """Transcribe full video audio using Whisper API (Phraser)."""
        self.log("[AI Transcription] Transcribing full video with Whisper API...")
        
        if not hasattr(self.phraser_client, 'api_key') or not self.phraser_client.api_key:
            raise Exception("Phraser API is not configured!")

        # Extract audio as compressed mp3 to minimize file size
        audio_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False).name
        cmd = [
            self.ffmpeg_path, "-y",
            "-i", video_path,
            "-vn",
            "-acodec", "libmp3lame",
            "-ar", "16000",
            "-ac", "1",
            "-b:a", "64k",
            audio_file
        ]
        self.log("  Extracting audio from video...")
        result = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        if result.returncode != 0:
            if os.path.exists(audio_file):
                os.unlink(audio_file)
            raise Exception(f"Failed to extract audio from video:\n{result.stderr[:200]}")
        
        file_size_mb = os.path.getsize(audio_file) / (1024 * 1024)
        self.log(f"  Audio file size: {file_size_mb:.1f} MB")
        
        # Get total audio duration
        from utils.helpers import get_media_duration
        total_duration = get_media_duration(audio_file, self.ffmpeg_path, SUBPROCESS_FLAGS)
        
        self.log(f"  Audio duration: {total_duration:.0f}s ({total_duration/60:.1f} min)")
        
        # Split into chunks if file is too large (>4MB to avoid proxy timeout)
        MAX_CHUNK_SIZE_MB = 4
        all_segments = []
        
        if file_size_mb <= MAX_CHUNK_SIZE_MB:
            self.log("  Sending to Whisper API...")
            self.set_progress("Transcribing audio with AI...", 0.3)
            segments = self._whisper_transcribe_file(audio_file, 0, source_lang)
            all_segments.extend(segments)
        else:
            chunk_count = int(file_size_mb / MAX_CHUNK_SIZE_MB) + 1
            chunk_duration = total_duration / chunk_count
            self.log(f"  File too large, splitting into {chunk_count} chunks (~{chunk_duration:.0f}s each)...")
            
            for i in range(chunk_count):
                if self.is_cancelled():
                    os.unlink(audio_file)
                    return []
                
                chunk_start = i * chunk_duration
                chunk_file = tempfile.NamedTemporaryFile(suffix='.mp3', delete=False).name
                
                cmd = [
                    self.ffmpeg_path, "-y",
                    "-i", audio_file,
                    "-ss", str(chunk_start),
                    "-t", str(chunk_duration),
                    "-acodec", "libmp3lame",
                    "-ar", "16000",
                    "-ac", "1",
                    "-b:a", "64k",
                    chunk_file
                ]
                subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
                
                chunk_size = os.path.getsize(chunk_file) / (1024 * 1024)
                self.log(f"  Transcribing chunk {i+1}/{chunk_count} ({chunk_size:.1f}MB, ~{chunk_duration:.0f}s)...")
                self.set_progress(f"Transcribing audio chunk {i+1}/{chunk_count}...", 
                                  0.3 + (0.2 * (i + 1) / chunk_count))
                
                segments = self._whisper_transcribe_file(chunk_file, chunk_start, source_lang)
                all_segments.extend(segments)
                
                try:
                    os.unlink(chunk_file)
                except Exception:
                    pass
        
        try:
            os.unlink(audio_file)
        except Exception:
            pass
        
        if not all_segments:
            raise Exception("Whisper API returned empty transcription. The video may have no speech.")
        
        self.log(f"  ✓ Transcription complete: {len(all_segments)} segments")
        return all_segments
    
    def _whisper_transcribe_file(self, audio_path: str, time_offset: float = 0, source_lang: str = "en") -> list:
        """Transcribe a single audio file with Whisper API using raw requests."""
        import threading
        
        file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
        base_url = str(self.phraser_client.base_url).rstrip("/")
        api_key = self.phraser_client.api_key
        
        # Build multipart form data
        url = f"{base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        
        form_data = {
            "model": self.whisper_model,
            "response_format": "verbose_json",
        }
        if source_lang and source_lang != "none":
            form_data["language"] = source_lang
        
        response_data = None
        api_error = None
        
        def _call_api():
            nonlocal response_data, api_error
            try:
                with open(audio_path, "rb") as f:
                    files = {"file": (os.path.basename(audio_path), f, "audio/mpeg")}
                    resp = requests.post(url, headers=headers, data=form_data, files=files, timeout=600)
                    resp.raise_for_status()
                    response_data = resp.json()
            except Exception as e:
                api_error = e
        
        api_thread = threading.Thread(target=_call_api, daemon=True)
        start_time = time.time()
        api_thread.start()
        
        TIMEOUT_SECONDS = 600
        while api_thread.is_alive():
            api_thread.join(timeout=15)
            if api_thread.is_alive():
                elapsed = time.time() - start_time
                if self.is_cancelled():
                    self.log(f"    ⚠️ Cancelled by user during Whisper API call")
                    return []
                if elapsed > TIMEOUT_SECONDS:
                    raise Exception(f"Whisper API timed out after {TIMEOUT_SECONDS}s")
                self.log(f"    ⏳ Waiting for Whisper API response... ({elapsed:.0f}s elapsed)")
        
        elapsed = time.time() - start_time
        
        if api_error:
            self.log(f"  ❌ Whisper API error after {elapsed:.1f}s: {api_error}")
            raise Exception(f"Whisper transcription failed:\n{str(api_error)}")
        
        if response_data is None:
            raise Exception("Whisper API returned no response.")
        
        segments = []
        if "segments" in response_data and response_data["segments"]:
            for seg in response_data["segments"]:
                text = seg.get("text", "").strip()
                if text:
                    segments.append({
                        "start": seg.get("start", 0) + time_offset,
                        "end": seg.get("end", 0) + time_offset,
                        "text": text
                    })
        
        return segments
