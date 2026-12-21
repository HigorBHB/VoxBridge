import os
import platform
from pathlib import Path

import PyInstaller.__main__


ROOT = Path(__file__).resolve().parent
PLATFORM_NAME = platform.system().lower()
ARCHITECTURE = platform.machine().lower()
ARCHITECTURE = {
    "amd64": "amd64",
    "x86_64": "x86_64",
    "arm64": "arm64",
    "aarch64": "arm64",
}.get(ARCHITECTURE, ARCHITECTURE)
APP_NAME = "VoxBridge-" + PLATFORM_NAME + "-" + ARCHITECTURE


def main():
    data_separator = os.pathsep
    PyInstaller.__main__.run(
        [
            "--noconfirm",
            "--onefile",
            "--name",
            APP_NAME,
            "--add-data",
            str(ROOT / "index.html") + data_separator + ".",
            "--add-data",
            str(ROOT / "glossary.json") + data_separator + ".",
            "--add-data",
            str(ROOT / "models") + data_separator + "models",
            "--add-data",
            str(ROOT / "assets") + data_separator + "assets",
            "--collect-all",
            "argostranslate",
            "--collect-all",
            "vosk",
            str(ROOT / "server.py"),
        ]
    )


if __name__ == "__main__":
    main()
