"""Build the Studio or combined Windows source ZIP from explicit public files."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "Greg-Studio-0.1.0-preview.2-local"
COMBINED_NAME = "Greg-0.1.0-preview.2"
MODULES = """
__init__ __main__ audio calibration calibration_ui controller guidance progress progress_ui
quality script_ui scripts store training ui widgets word_check
""".split()
ART = "clipped consistency dynamic headset healthy laptop microphone noise room silence trim voiceover".split()
ICONS = "back check library microphone next play record settings stop youtube".split()
COMMON = [
    "requirements/studio.txt", "eval/prompts.json",
    "gregg/branding.py", "website/favicon.svg", "website/wordmark.svg",
    "website/favicon.ico",
    "gregg/__init__.py", "gregg/references.py", "gregg/studio_benchmark.py",
    "gregg/studio/prompts.json", "gregg/studio/assets/README.md",
    *(f"gregg/studio/{name}.py" for name in MODULES),
    *(f"gregg/studio/assets/{name}.svg" for name in ART),
    *(f"gregg/studio/assets/icons/{name}.svg" for name in ICONS),
]
FILES = COMMON + ["STUDIO.md", "Studio.cmd", "scripts/create-shortcut.ps1"]
COMBINED = COMMON + [
    "Greg.cmd", "Greg-Setup.txt", "preview/combined.py", "preview/speak.svg", "preview/training.svg",
    "gregg/speech/__init__.py", "gregg/speech/core.py", "gregg/speech/ui.py",
    "gregg/qwen_worker.py", "synth_qwen.py", "scripts/setup-qwen.ps1", "docs/SETUP.md",
    "requirements/qwen.txt", "requirements/constraints-qwen-win-py312.txt",
]


def build(combined=False):
    name, files = (COMBINED_NAME, COMBINED) if combined else (NAME, FILES)
    dest = ROOT / "output" / "releases"
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / f"{name}.zip"
    with ZipFile(archive, "w") as package:
        for path in sorted(files):
            src = ROOT / path
            if src.resolve(strict=True) != src:
                raise ValueError(f"Refusing redirected source {path}")
            data = src.read_bytes() if path.endswith(".ico") else src.read_text(encoding="utf-8")
            if path.endswith((".cmd", ".txt")):
                data = data.replace("\n", "\r\n")
            package.writestr(ZipInfo(f"{name}/{path}"), data, compress_type=ZIP_DEFLATED)
    with ZipFile(archive) as package:
        if package.testzip() or len(package.namelist()) != len(set(files)):
            raise ValueError("Invalid Greg archive")
    checksum = sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    print(f"{archive} ({len(files)} files)\nSHA256 {checksum}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--combined", action="store_true", help="Include Speak and launch both tools in one window")
    build(parser.parse_args().combined)
