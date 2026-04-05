"""
Shared constants for FreeDubing
"""

import sys
import subprocess

# Hide console window on Windows for subprocess calls
SUBPROCESS_FLAGS = 0
if sys.platform == "win32":
    SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW
