"""
TTS Engine Module for FreeDubing
Handles generating dubbing audio using TTS APIs and syncing duration with the original video.
"""

import os
import time
import subprocess
import tempfile
import threading
import requests
import base64
from pathlib import Path
from utils.logger import debug_log
from utils.helpers import get_app_dir, get_ffmpeg_path

# TTS Support config
SUPPORTED_LANGUAGES = {
    "en": {"name": "English", "tts_voice": "alloy"},
    "id": {"name": "Indonesian", "tts_voice": "nova"},
    "ja": {"name": "Japanese", "tts_voice": "shimmer"},
    "ko": {"name": "Korean", "tts_voice": "echo"},
}

from utils.constants import SUBPROCESS_FLAGS

class TTSEngine:
    def __init__(self, dubber_client, model="tts-1", log_callback=None, progress_callback=None, cancel_check=None):
        self.dubber_client = dubber_client
        self.model = model
        self.log = log_callback or print
        self.set_progress = progress_callback or (lambda s, p: None)
        self.is_cancelled = cancel_check or (lambda: False)
        self.ffmpeg_path = get_ffmpeg_path()
        
        # Check if using Gemini or OpenAI
        self.is_gemini = False
        if hasattr(self.dubber_client, 'base_url') and 'generativelanguage.googleapis.com' in str(self.dubber_client.base_url):
            self.is_gemini = True
            try:
                from google import genai
                self.genai_client = genai.Client(api_key=self.dubber_client.api_key)
            except ImportError:
                self.log("  ⚠ google-genai library not found. Gemini TTS will fall back to REST API.")
                self.genai_client = None

    def _get_audio_duration(self, audio_path: str) -> float:
        """Get exact duration of an audio file in seconds"""
        from utils.helpers import get_media_duration
        return get_media_duration(audio_path, self.ffmpeg_path, SUBPROCESS_FLAGS)
        
    def _get_video_duration(self, video_path: str) -> float:
        """Get exact duration of video file in seconds"""
        from utils.helpers import get_media_duration
        return get_media_duration(video_path, self.ffmpeg_path, SUBPROCESS_FLAGS)

    def _generate_single_tts_openai(self, text: str, voice: str, output_path: str):
        """Generate single TTS using OpenAI"""
        max_retries = 3
        for attempt in range(max_retries):
            if self.is_cancelled():
                raise Exception("Cancelled by user")
                
            try:
                response = self.dubber_client.audio.speech.create(
                    model=self.model,
                    voice=voice,
                    input=text,
                    speed=1.0 # Base speed
                )
                response.stream_to_file(output_path)
                return True
            except Exception as e:
                self.log(f"  ⚠ OpenAI TTS error (attempt {attempt+1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                else:
                    raise e
                    
        return False

    def _generate_single_tts_gemini(self, text: str, output_path: str):
        """Generate single TTS using Gemini API
        Requires models/ prefix in the voice name
        """
        api_key = self.dubber_client.api_key
        # Use v1alpha for TTS capabilities on Gemini if flash is used
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={api_key}"
        
        headers = {'Content-Type': 'application/json'}
        
        data = {
            "contents": [{
                "parts": [{"text": text}]
            }],
            "tools": [{"speech_generation": {}}],
        }
        
        max_retries = 3
        for attempt in range(max_retries):
            if self.is_cancelled():
                raise Exception("Cancelled by user")
            try:
                response = requests.post(url, headers=headers, json=data, timeout=60)
                response.raise_for_status()
                
                resp_json = response.json()
                
                # Check for audio in response
                try:
                    candidates = resp_json.get("candidates", [])
                    if candidates and "content" in candidates[0]:
                        parts = candidates[0]["content"].get("parts", [])
                        for part in parts:
                            if "inlineData" in part and part["inlineData"].get("mimeType", "").startswith("audio/"):
                                audio_b64 = part["inlineData"]["data"]
                                audio_bytes = base64.b64decode(audio_b64)
                                
                                # Write raw PCM/WAV data
                                temp_wav = output_path + ".temp.wav"
                                with open(temp_wav, "wb") as f:
                                    f.write(audio_bytes)
                                    
                                # Convert to MP3
                                cmd = [
                                    self.ffmpeg_path, "-y",
                                    "-i", temp_wav,
                                    "-c:a", "libmp3lame",
                                    "-b:a", "192k",
                                    output_path
                                ]
                                subprocess.run(cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
                                os.unlink(temp_wav)
                                return True
                except Exception as e:
                     self.log(f"  ⚠ Error parsing Gemini Audio response: {e}")
                     
                # Fallback if no audio found but API call succeeded
                raise Exception("No audio generated by Gemini models.")
                
            except requests.exceptions.RequestException as e:
                self.log(f"  ⚠ Gemini TTS network error (attempt {attempt+1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
            except Exception as e:
                 self.log(f"  ⚠ Gemini TTS parsing error: {e}")
                 if attempt < max_retries - 1:
                     time.sleep(2)
                     
        return False
        
    def _fit_audio_to_duration(self, audio_path: str, target_duration: float, max_speed: float = 2.0) -> str:
        """
        Adjust audio file duration to match target duration.
        If shorter: Pad with silence.
        If longer: Map speed up to `max_speed`. If still too long, crop.
        Returns path to processed file (or same if no change needed).
        """
        current_duration = self._get_audio_duration(audio_path)
        if current_duration <= 0 or target_duration <= 0:
            return audio_path
            
        # Tolerance of 0.1 seconds
        if abs(current_duration - target_duration) < 0.1:
            return audio_path
            
        fitted_path = audio_path + ".fitted.mp3"
        
        if current_duration < target_duration:
            # Too short -> pad with silence
            # We use atempo=1.0 just to process, but apad pads the end until exact duration is met
            cmd = [
                self.ffmpeg_path, "-y",
                "-i", audio_path,
                "-af", "apad",
                "-t", str(target_duration),
                fitted_path
            ]
            subprocess.run(cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
            
        else:
            # Too long -> speed up
            speed_ratio = current_duration / target_duration
            actual_speed = min(speed_ratio, max_speed)
            
            # Since atempo filter only supports 0.5 to 100.0
            cmd = [
                 self.ffmpeg_path, "-y",
                 "-i", audio_path,
                 "-filter:a", f"atempo={actual_speed}",
                 "-t", str(target_duration), # Hard cut if max_speed wasn't enough
                 fitted_path
            ]
            subprocess.run(cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
            
        return fitted_path if os.path.exists(fitted_path) else audio_path
        

    def generate_dubbing_track(self, segments: list, original_video_path: str, temp_dir: Path, target_lang: str = "id") -> str:
        """
        Generate a full dubbing audio track matched perfectly to the original video duration.
        """
        self.log(f"[TTS] Generating dubbing audio for {len(segments)} segments...")
        
        voice = SUPPORTED_LANGUAGES.get(target_lang, SUPPORTED_LANGUAGES["id"]).get("tts_voice", "nova")
        
        # 1. Generate individual TTS segments and fit them to their allowed time slots
        segment_files = []
        
        for i, seg in enumerate(segments):
            if self.is_cancelled():
                return None
                
            self.set_progress(f"Generating TTS for segment {i+1}/{len(segments)}...", 0.6 + (0.2 * i/len(segments)))
            
            start_time = seg['start']
            end_time = seg['end']
            duration = end_time - start_time
            text = seg.get('translated_text', seg.get('text', ''))
            
            if not text.strip():
                # Empty segment -> pure silence
                silence_file = temp_dir / f"silence_{i}.mp3"
                cmd = [
                    self.ffmpeg_path, "-y",
                    "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=mono",
                    "-t", str(duration),
                    "-q:a", "9",
                    "-acodec", "libmp3lame",
                    str(silence_file)
                ]
                subprocess.run(cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
                segment_files.append((start_time, end_time, duration, str(silence_file)))
                continue
                
            # Generate TTS
            raw_audio_file = str(temp_dir / f"tts_raw_{i}.mp3")
            success = False
            
            if self.is_gemini:
                success = self._generate_single_tts_gemini(text, raw_audio_file)
            else:
                 success = self._generate_single_tts_openai(text, voice, raw_audio_file)
                 
            if not success or not os.path.exists(raw_audio_file):
                 self.log(f"  ⚠ Failed to generate TTS for segment {i}. Using silence fallback.")
                 raw_audio_file = str(temp_dir / f"tts_raw_{i}.mp3") # Ensure path variable isn't broken
                 # Create silence as fallback
                 cmd = [
                    self.ffmpeg_path, "-y",
                    "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=mono",
                    "-t", str(duration),
                    "-acodec", "libmp3lame",
                    raw_audio_file
                ]
                 subprocess.run(cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
            
            # Fit the audio exactly into the duration slot
            fitted_file = self._fit_audio_to_duration(raw_audio_file, duration)
            segment_files.append((start_time, end_time, duration, fitted_file))
            
            # Clean up raw if fitted differently
            if fitted_file != raw_audio_file and os.path.exists(raw_audio_file):
                try: os.unlink(raw_audio_file)
                except Exception: pass
                
        # 2. Concat all segments into a monolithic track with padding for gaps
        self.set_progress("Stitching audio segments together...", 0.85)
        self.log(f"  Concatenating {len(segment_files)} segments...")
        
        concat_list_file = temp_dir / "concat_list.txt"
        
        video_duration = self._get_video_duration(original_video_path)
        
        with open(concat_list_file, "w", encoding='utf-8') as f:
            last_end_time = 0.0
            
            for start_time, end_time, dur, file_path in segment_files:
                # Add gap silence if necessary
                if start_time > last_end_time + 0.1: # 100ms tolerance
                    gap_duration = start_time - last_end_time
                    gap_file = temp_dir / f"gap_{last_end_time}_{start_time}.mp3"
                    cmd = [
                        self.ffmpeg_path, "-y",
                        "-f", "lavfi",
                        "-i", "anullsrc=r=44100:cl=mono",
                        "-t", str(gap_duration),
                        "-acodec", "libmp3lame",
                        str(gap_file)
                    ]
                    subprocess.run(cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
                    f.write(f"file '{gap_file}'\n")
                    
                # Add actual audio segment
                # Escape path for concat demuxer
                safe_path = file_path.replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")
                last_end_time = end_time

        # Concat
        stitched_audio = str(temp_dir / "stitched_dub.mp3")
        concat_cmd = [
             self.ffmpeg_path, "-y",
             "-f", "concat",
             "-safe", "0",
             "-i", str(concat_list_file),
             "-c", "copy",
             stitched_audio
        ]
        
        result = subprocess.run(concat_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        if result.returncode != 0:
             self.log(f"Concat failed: {result.stderr}")
             raise Exception(f"Failed to concat audio segments. FFmpeg trace: {result.stderr}")
        
        # 3. Final alignment and padding to exact video length
        final_dub_track = str(temp_dir / "final_dub.mp3")
        self.log(f"  Finalizing audio to match video duration: {video_duration}s")
        
        # apad = pad audio with silence, -t video_duration = hard stop at video duration
        final_cmd = [
             self.ffmpeg_path, "-y",
             "-i", stitched_audio,
             "-af", "apad",
             "-t", str(video_duration),
             final_dub_track
        ]
        
        subprocess.run(final_cmd, capture_output=True, creationflags=SUBPROCESS_FLAGS)
        
        return final_dub_track

