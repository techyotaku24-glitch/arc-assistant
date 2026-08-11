import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"
APP_NAME = "ArcAssistant"


def run(cmd):
    print("Running:", cmd)
    subprocess.check_call(cmd, shell=True)


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    if BUILD.exists():
        shutil.rmtree(BUILD)

    run(f"pyinstaller --name {APP_NAME} --onefile --windowed --icon \"{ROOT / 'app logo.ico'}\" --add-data \"{ROOT / 'splash.html'}; .\" --add-data \"{ROOT / 'splash.css'}; .\" --add-data \"{ROOT / 'index.html'}; .\" --add-data \"{ROOT / 'config.json'}; .\" --add-data \"{ROOT / 'app logo.jpg'}; .\" --add-data \"{ROOT / 'themes'}; themes\" app.py")

    print("Build complete. Output is in dist/ArcAssistant.exe")


if __name__ == "__main__":
    main()
