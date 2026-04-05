"""
Logging utilities for FreeDubing
"""

import sys
import os
import traceback
from datetime import datetime
from pathlib import Path


# Enable console logging when running from terminal (not frozen)
DEBUG_MODE = not getattr(sys, 'frozen', False)

# Error log file path (will be set by setup_error_logging)
ERROR_LOG_FILE = None

# Session loggers registry
SESSION_LOGGERS = {}

import logging


def setup_error_logging(app_dir: Path):
    """Setup error logging to file
    
    Args:
        app_dir: Application directory where error.log will be created
    """
    global ERROR_LOG_FILE
    ERROR_LOG_FILE = app_dir / "error.log"
    
    # Create log file if not exists
    if not ERROR_LOG_FILE.exists():
        ERROR_LOG_FILE.touch()
    
    # Redirect stderr to file for uncaught exceptions
    sys.stderr = ErrorLogWriter(ERROR_LOG_FILE)


class ErrorLogWriter:
    """Custom writer that writes to both file and devnull"""
    
    def __init__(self, log_file: Path):
        self.log_file = log_file
        self.terminal = sys.__stderr__  # Keep reference to original stderr
    
    def write(self, message):
        """Write message to log file"""
        if message.strip():  # Only write non-empty messages
            try:
                with open(self.log_file, 'a', encoding='utf-8') as f:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    f.write(f"[{timestamp}] {message}")
                    if not message.endswith('\n'):
                        f.write('\n')
            except Exception:
                pass  # Silently fail if can't write to log
    
    def flush(self):
        """Flush - required for file-like object"""
        pass


def debug_log(msg):
    """Log to console only in debug mode (running from terminal)"""
    if DEBUG_MODE:
        print(f"[DEBUG] {msg}")


def log_error(error_msg: str, exception: Exception = None):
    """Log error to file with timestamp and traceback
    
    Args:
        error_msg: Human-readable error message
        exception: Optional exception object to log traceback
    """
    if ERROR_LOG_FILE is None:
        return
    
    try:
        with open(ERROR_LOG_FILE, 'a', encoding='utf-8') as f:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"\n{'='*80}\n")
            f.write(f"[{timestamp}] ERROR\n")
            f.write(f"{'='*80}\n")
            f.write(f"{error_msg}\n")
            
            if exception:
                f.write(f"\nException Type: {type(exception).__name__}\n")
                f.write(f"Exception Message: {str(exception)}\n")
                f.write(f"\nTraceback:\n")
                f.write(traceback.format_exc())
            
            f.write(f"{'='*80}\n\n")
    except Exception:
        pass  # Silently fail if can't write to log


def get_error_log_path() -> Path:
    """Get the path to error log file"""
    return ERROR_LOG_FILE


def get_session_logger(session_id: str, log_file: Path):
    """Create or get a logger for a specific session"""
    if session_id in SESSION_LOGGERS:
        return SESSION_LOGGERS[session_id]
        
    logger = logging.getLogger(f"session_{session_id}")
    logger.setLevel(logging.INFO)
    
    # Don't propagate to root logger to avoid duplicate logs if root is configured
    logger.propagate = False 
    
    # Clear existing handlers
    if logger.hasHandlers():
        logger.handlers.clear()
        
    # File handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    formatter = logging.Formatter('[%(asctime)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Console handler (only in debug mode)
    if DEBUG_MODE:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(logging.Formatter(f'[Session {session_id}] %(message)s'))
        logger.addHandler(console_handler)
        
    SESSION_LOGGERS[session_id] = logger
    return logger


def close_session_logger(session_id: str):
    """Close FileHandlers for a session logger to free resources"""
    if session_id in SESSION_LOGGERS:
        logger = SESSION_LOGGERS[session_id]
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)
        del SESSION_LOGGERS[session_id]


def setup_logger():
    """Setup root logger (used by app.py)"""
    pass # Can be expanded later if app-wide logging is needed
