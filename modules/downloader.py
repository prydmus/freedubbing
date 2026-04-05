"""
Downloader Module for FreeDubing
Handles downloading YouTube videos and subtitles using yt-dlp.
"""

import os
import subprocess
import re
from pathlib import Path
from utils.logger import debug_log
from utils.helpers import get_deno_path, get_ffmpeg_path, is_ytdlp_module_available

# Import yt-dlp module if available
try:
    import yt_dlp
    YTDLP_MODULE_AVAILABLE = True
except ImportError:
    YTDLP_MODULE_AVAILABLE = False

from utils.constants import SUBPROCESS_FLAGS


class Downloader:
    def __init__(self, temp_dir: Path, subtitle_lang: str = "en", log_callback=None, progress_callback=None, cancel_check=None):
        self.temp_dir = temp_dir
        self.subtitle_lang = subtitle_lang
        self.log = log_callback or print
        self.set_progress = progress_callback or (lambda s, p: None)
        self.is_cancelled = cancel_check or (lambda: False)
        
        # Tools
        self.ffmpeg_path = get_ffmpeg_path()
        self.deno_path = get_deno_path()
        self.ytdlp_path = "yt-dlp"

    def get_available_subtitles(self, url: str, cookies_path: str = None) -> dict:
        """Fetch available subtitles for the video"""
        if YTDLP_MODULE_AVAILABLE:
            return self._get_subtitles_module(url, cookies_path)
        else:
            return self._get_subtitles_subprocess(url, cookies_path)

    def _get_subtitles_module(self, url: str, cookies_path: str) -> dict:
        """Get subtitles using yt-dlp Python module"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'listsubtitles': True,
        }
        
        if cookies_path and Path(cookies_path).exists():
            ydl_opts['cookiefile'] = str(cookies_path)
            
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                
                available_subs = {}
                
                # Check normal subtitles
                if 'subtitles' in info:
                    for lang, subs in info['subtitles'].items():
                        for sub in subs:
                            if sub.get('ext') in ['vtt', 'srv1', 'srv2', 'srv3', 'ttml', 'json3']:
                                available_subs[lang] = lang
                                break
                                
                # Check automatic subtitles
                if 'automatic_captions' in info:
                    for lang, subs in info['automatic_captions'].items():
                        if lang not in available_subs:
                            for sub in subs:
                                if sub.get('ext') in ['vtt', 'srv1', 'srv2', 'srv3', 'ttml', 'json3']:
                                    available_subs[lang] = f"{lang} (auto)"
                                    break
                
                return available_subs
        except Exception as e:
            self.log(f"Failed to get subtitles info: {e}")
            return {}

    def _get_subtitles_subprocess(self, url: str, cookies_path: str) -> dict:
        """Get subtitles using yt-dlp CLI"""
        cmd = [self.ytdlp_path, "--list-subs", url]
        
        if cookies_path and Path(cookies_path).exists():
            cmd.extend(["--cookies", str(cookies_path)])
            
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS, timeout=30)
            
            if result.returncode != 0:
                self.log(f"Failed to get subtitles list: {result.stderr}")
                return {}
                
            output = result.stdout
            available_subs = {}
            
            # Parse yt-dlp output
            in_auto_subs = False
            in_normal_subs = False
            
            for line in output.split('\n'):
                line = line.strip()
                if not line or line.startswith('[') or line.startswith('Language'):
                    continue
                    
                if "Available automatic captions" in line:
                    in_auto_subs = True
                    in_normal_subs = False
                    continue
                elif "Available subtitles" in line:
                    in_auto_subs = False
                    in_normal_subs = True
                    continue
                    
                parts = line.split()
                if len(parts) >= 1:
                    lang = parts[0]
                    if len(lang) >= 2 and lang[0].islower() and lang[1].islower():  # Check if it looks like a language code
                        if in_normal_subs:
                            available_subs[lang] = lang
                        elif in_auto_subs and lang not in available_subs:
                            available_subs[lang] = f"{lang} (auto)"
                            
            return available_subs
        except Exception as e:
            self.log(f"Subprocess error getting subtitles: {e}")
            return {}

    def download(self, url: str, cookies_path: str = None) -> tuple:
        """Download video and subtitle. Returns (video_path, srt_path, video_info)"""
        # Ensure temp dir exists
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        if YTDLP_MODULE_AVAILABLE:
            return self._download_module(url, cookies_path)
        else:
            return self._download_subprocess(url, cookies_path)

    def _download_module(self, url: str, cookies_path: str = None) -> tuple:
        self.log(f"  Using yt-dlp module v{yt_dlp.version.__version__}")
        
        video_info = {}
        
        def progress_hook(d):
            if self.is_cancelled():
                raise Exception("Cancelled by user")
            
            if d['status'] == 'downloading':
                percent_str = d.get('_percent_str', '0%').strip()
                match = re.search(r'(\d+\.?\d*)%', percent_str)
                if match:
                    percent = float(match.group(1))
                    self.set_progress(f"Downloading video... {percent:.1f}%", 0.05 + percent / 100 * 0.2)
            elif d['status'] == 'finished':
                self.log("  Download finished, processing...")
                self.set_progress("Processing downloaded file...", 0.25)

        # High-quality format selector (Cap at 1080p for performance)
        format_selector = "bestvideo[height>=720][height<=1080]+bestaudio/best[height>=720][height<=1080]/bestvideo+bestaudio/best"
        
        ydl_opts = {
            'format': format_selector,
            'format_sort': ['res', 'br'],
            'merge_output_format': 'mp4',
            'outtmpl': str(self.temp_dir / 'source.%(ext)s'),
            'progress_hooks': [progress_hook],
            'quiet': True,
            'no_warnings': False,
            'extract_flat': False,
            'extractor_args': {'youtube': {'player_client': ['android_vr', 'web']}},
        }
        
        if self.subtitle_lang and self.subtitle_lang != "none":
            ydl_opts['writesubtitles'] = True
            ydl_opts['writeautomaticsub'] = True
            # Request source language
            ydl_opts['subtitleslangs'] = [self.subtitle_lang]
            ydl_opts['subtitlesformat'] = 'srt'
            self.log(f"  Requesting subtitle language: {self.subtitle_lang}")
            
        if self.deno_path and Path(self.deno_path).exists():
            ydl_opts['js_runtimes'] = {'deno': {'path': self.deno_path}}
            ydl_opts['remote_components'] = ['ejs:github']
            
        if self.ffmpeg_path and Path(self.ffmpeg_path).exists():
            ydl_opts['ffmpeg_location'] = str(Path(self.ffmpeg_path).parent)
            if self.subtitle_lang and self.subtitle_lang != "none":
                ydl_opts['postprocessors'] = [{
                    'key': 'FFmpegSubtitlesConvertor',
                    'format': 'srt',
                }]
                
        if cookies_path and Path(cookies_path).exists():
            ydl_opts['cookiefile'] = str(cookies_path)
            self.log(f"  Using cookies from: {cookies_path}")
            
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    video_info = {
                        "title": info.get("title", ""),
                        "description": (info.get("description", "") or "")[:2000],
                        "channel": info.get("channel", ""),
                    }
                ydl.download([url])
                
        except Exception as e:
            last_error = str(e)
            self.log(f"  ✗ Failed: {last_error[:100]}")
            if "403" in last_error or "Forbidden" in last_error:
                 raise Exception("ERROR: YouTube menolak akses (HTTP 403 Forbidden). Cookies mungkin expired.")
            raise Exception(f"Download failed!\n\n{last_error}")
            
        video_path = self.temp_dir / "source.mp4"
        srt_path = self.temp_dir / f"source.{self.subtitle_lang}.srt"
        
        if not srt_path.exists():
            available_subs = list(self.temp_dir.glob("source.*.srt"))
            if available_subs:
                srt_path = available_subs[0]
                detected_lang = srt_path.stem.split('.')[-1]
                self.log(f"  ⚠ {self.subtitle_lang} subtitle not found, using {detected_lang} instead")
            else:
                srt_path = None
                self.log(f"  ✗ No subtitle found for language: {self.subtitle_lang}")
                
        return str(video_path), str(srt_path) if srt_path else None, video_info

    def _download_subprocess(self, url: str, cookies_path: str = None) -> tuple:
        self.log(f"  Using yt-dlp CLI")
        video_info = {}
        
        # Get video info first
        info_cmd = [self.ytdlp_path, "--dump-json", url]
        if cookies_path and Path(cookies_path).exists():
            info_cmd.extend(["--cookies", str(cookies_path)])
            
        try:
            info_result = subprocess.run(info_cmd, capture_output=True, text=True, creationflags=SUBPROCESS_FLAGS)
            import json
            if info_result.returncode == 0:
                for line in info_result.stdout.strip().split('\n'):
                    if line:
                        try:
                            info = json.loads(line)
                            video_info = {
                                "title": info.get("title", ""),
                                "description": (info.get("description", "") or "")[:2000],
                                "channel": info.get("channel", ""),
                            }
                            break
                        except json.JSONDecodeError:
                            continue
        except Exception as e:
            self.log(f"  Warning: Failed to get video info: {e}")

        cmd = [
            self.ytdlp_path,
            "-f", "bestvideo[height>=720][height<=1080]+bestaudio/best[height>=720][height<=1080]/bestvideo+bestaudio/best",
            "--merge-output-format", "mp4",
            "-o", str(self.temp_dir / 'source.%(ext)s'),
            "--newline"
        ]
        
        if self.subtitle_lang and self.subtitle_lang != "none":
            cmd.extend([
                "--write-sub",
                "--write-auto-sub",
                "--sub-lang", self.subtitle_lang,
                "--sub-format", "srt",
                "--convert-subs", "srt"
            ])
            
        if self.ffmpeg_path and Path(self.ffmpeg_path).exists():
            cmd.extend(["--ffmpeg-location", str(Path(self.ffmpeg_path).parent)])
            
        if cookies_path and Path(cookies_path).exists():
            cmd.extend(["--cookies", str(cookies_path)])
            
        cmd.append(url)
        
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, 
                                 text=True, bufsize=1, universal_newlines=True,
                                 creationflags=SUBPROCESS_FLAGS)
                                 
        while True:
            if self.is_cancelled():
                process.terminate()
                raise Exception("Cancelled by user")
                
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
                
            if line:
                line = line.strip()
                if "[download]" in line and "%" in line:
                    match = re.search(r'(\d+\.?\d*)%', line)
                    if match:
                        percent = float(match.group(1))
                        self.set_progress(f"Downloading video... {percent:.1f}%", 0.05 + percent / 100 * 0.2)
                        
        if process.returncode != 0:
            raise Exception(f"yt-dlp command failed with code {process.returncode}")
            
        video_path = self.temp_dir / "source.mp4"
        srt_path = self.temp_dir / f"source.{self.subtitle_lang}.srt"
        
        if not srt_path.exists():
            available_subs = list(self.temp_dir.glob("source.*.srt"))
            if available_subs:
                srt_path = available_subs[0]
                detected_lang = srt_path.stem.split('.')[-1]
                self.log(f"  ⚠ {self.subtitle_lang} subtitle not found, using {detected_lang} instead")
            else:
                srt_path = None
                self.log(f"  ✗ No subtitle found for language: {self.subtitle_lang}")
                
        return str(video_path), str(srt_path) if srt_path else None, video_info
