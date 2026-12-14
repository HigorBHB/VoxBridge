import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "models"
VOSK_MODELS = {
    "vosk-model-small-en-us-0.15": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
    "vosk-model-small-pt-0.3": "https://alphacephei.com/vosk/models/vosk-model-small-pt-0.3.zip",
}
ARGOS_PAIRS = (("en", "pt"), ("pt", "en"))


def download_vosk_model(name, url):
    destination = MODEL_DIR / name
    if destination.is_dir():
        print("Speech model already installed:", name)
        return

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODEL_DIR) as temporary_directory:
        temporary_path = Path(temporary_directory)
        archive_path = temporary_path / (name + ".zip")
        request = urllib.request.Request(url, headers={"User-Agent": "VoxBridge/1.0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            with archive_path.open("wb") as archive_file:
                shutil.copyfileobj(response, archive_file)

        with zipfile.ZipFile(archive_path) as archive:
            root = temporary_path.resolve()
            for entry in archive.infolist():
                extracted_path = (temporary_path / entry.filename).resolve()
                if extracted_path != root and root not in extracted_path.parents:
                    raise ValueError("Speech model archive contains an invalid path.")
            archive.extractall(temporary_path)

        extracted_model = temporary_path / name
        if not extracted_model.is_dir():
            raise RuntimeError("Downloaded speech model did not contain its expected folder.")
        shutil.move(str(extracted_model), str(destination))
    print("Installed speech model:", name)


def install_argos_pairs():
    import argostranslate.package

    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    installed = argostranslate.package.get_installed_packages()

    for source, target in ARGOS_PAIRS:
        if any(
            package.from_code == source and package.to_code == target
            for package in installed
        ):
            print("Translation model already installed:", source, "to", target)
        else:
            package = next(
                (
                    candidate
                    for candidate in available
                    if candidate.from_code == source and candidate.to_code == target
                ),
                None,
            )
            if package is None:
                raise RuntimeError("Argos has no model for " + source + " to " + target)
            print("Downloading translation model:", source, "to", target)
            argostranslate.package.install_from_path(package.download())
            installed = argostranslate.package.get_installed_packages()


def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for source, target in ARGOS_PAIRS:
        marker = MODEL_DIR / ("argos-" + source + "-" + target + ".ready")
        marker.unlink(missing_ok=True)
    print("This one-time setup downloads English/Portuguese offline speech and translation models.")
    for name, url in VOSK_MODELS.items():
        download_vosk_model(name, url)
    install_argos_pairs()
    import argostranslate.translate

    for source, target in ARGOS_PAIRS:
        sample = argostranslate.translate.translate(
            "VoxBridge offline model check." if source == "en" else "Teste do modelo offline VoxBridge.",
            source,
            target,
        )
        if not isinstance(sample, str) or not sample.strip():
            raise RuntimeError("Offline translation model failed its readiness check.")
        marker = MODEL_DIR / ("argos-" + source + "-" + target + ".ready")
        marker.write_text("ready\n", encoding="utf-8")
    print("Offline setup complete. You can now run start.ps1 without internet.")


if __name__ == "__main__":
    main()
