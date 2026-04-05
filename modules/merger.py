"""
Merger Module for FreeDubing
Handles replacing the original video audio track with the dubbing track.
"""

import os
import subprocess
from pathlib import Path
from utils.logger import debug_log
from utils.helpers import get_ffmpeg_path

from utils.constants import SUBPROCESS_FLAGS


class Merger:
    def __init__(self, log_callback=None, progress_callback=None, cancel_check=None):
        self.log = log_callback or print
        self.set_progress = progress_callback or (lambda s, p: None)
        self.is_cancelled = cancel_check or (lambda: False)
        self.ffmpeg_path = get_ffmpeg_path()

    def merge_dubbed_audio(self, video_path: str, dubbed_audio_path: str, output_path: str) -> str:
        """
        Ganti audio original SEPENUHNYA dengan audio dubbing menggunakan FFmpeg.
        - Buang seluruh audio track original
        - Map video stream dari input 0 (video yt)
        - Map audio stream dari input 1 (dubbed_audio_path)
        """
        self.log("[Merging] Replacing original audio with dubbed track...")
        self.set_progress("Merging final video...", 0.95)
        
        if not os.path.exists(video_path):
             raise FileNotFoundError(f"Original video not found: {video_path}")
        if not os.path.exists(dubbed_audio_path):
             raise FileNotFoundError(f"Dubbed audio not found: {dubbed_audio_path}")

        # Get exact video duration
        from utils.helpers import get_media_duration
        video_duration = get_media_duration(video_path, self.ffmpeg_path, SUBPROCESS_FLAGS)
            
        self.log(f"  Target Video Duration: {video_duration}s")
        
        # Merge Command
        cmd = [
            self.ffmpeg_path, '-y',
            '-i', video_path,           # Input 0: Video
            '-i', dubbed_audio_path,    # Input 1: Audio
            '-c:v', 'copy',             # Copy video codecs exactly
            '-c:a', 'aac',              # Re-encode audio to proper format for mp4
            '-b:a', '192k',
            '-map', '0:v:0',            # Video from input 0
            '-map', '1:a:0',            # Audio from input 1
            '-shortest',                # Ensure no weird length mismatch tails
            output_path
        ]
        
        if video_duration > 0:
             # Make extra sure by locking output to exact video duration
             cmd.insert(-1, "-t")
             cmd.insert(-1, str(video_duration))
             
        process = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
        
        if process.returncode != 0:
            self.log(f"  ✗ FFmpeg Merge Error: {process.stderr[-500:]}")
            raise Exception(f"Failed to merge final video: {process.stderr[-200:]}")
            
        if os.path.exists(output_path):
            self.log(f"  ✓ Final video successfully merged: {os.path.basename(output_path)}")
            self.set_progress("Done!", 1.0)
            return output_path
        else:
            raise Exception("Output file was not created by FFmpeg.")
