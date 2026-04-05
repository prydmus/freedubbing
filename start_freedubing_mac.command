#!/bin/bash
# FreeDubbing Mac Launcher
# Uses the working virtual environment from Source Code Apps

# Get the directory where this script is located
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR"

echo "Starting FreeDubbing..."
echo "Activating virtual environment..."

# Check if the virtual environment exists in Source Code Apps
VENV_PATH="../Source Code Apps/.venv"

if [ -d "$VENV_PATH" ]; then
    source "$VENV_PATH/bin/activate"
    echo "Virtual environment activated."
else
    echo "Error: Virtual environment not found at $VENV_PATH"
    echo "Please ensure 'Source Code Apps' folder exists next to 'FreeDubing'"
    echo "Press any key to exit..."
    read -n 1 -s
    exit 1
fi

# Run the app
python3 app.py

# Keep terminal open if app crashes
if [ $? -ne 0 ]; then
    echo ""
    echo "Application crashed or was terminated with an error."
    echo "Press any key to exit..."
    read -n 1 -s
fi
