"""Build a Studio-only source preview from a fixed set of public files."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "Greg-Studio-0.1.0-preview.1"
MODULES = """
__init__ __main__ audio calibration calibration_ui controller guidance progress progress_ui
quality script_ui scripts store training ui widgets word_check
""".split()
ART = "clipped consistency dynamic headset healthy laptop microphone noise room silence trim voiceover".split()
ICONS = "back check library microphone next play record settings stop youtube".split()
FILES = [
    "STUDIO.md", "Studio.cmd", "requirements/studio.txt", "eval/prompts.json",
    "gregg/__init__.py", "gregg/references.py", "gregg/studio_benchmark.py",
    "gregg/studio/prompts.json", "gregg/studio/assets/README.md",
    *(f"gregg/studio/{name}.py" for name in MODULES),
    *(f"gregg/studio/assets/{name}.svg" for name in ART),
    *(f"gregg/studio/assets/icons/{name}.svg" for name in ICONS),
]


def build():
    dest = ROOT / "output" / "releases"
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / f"{NAME}.zip"
    with ZipFile(archive, "w") as package:
        for path in sorted(FILES):
            src = ROOT / path
            if src.resolve(strict=True) != src:
                raise ValueError(f"Refusing redirected source {path}")
            data = src.read_text(encoding="utf-8")
            if path.endswith(".cmd"):
                data = data.replace("\n", "\r\n")
            package.writestr(ZipInfo(f"{NAME}/{path}"), data, compress_type=ZIP_DEFLATED)
    with ZipFile(archive) as package:
        if package.testzip() or len(package.namelist()) != len(set(FILES)):
            raise ValueError("Invalid Studio archive")
    checksum = sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
    print(f"{archive} ({len(FILES)} files)\nSHA256 {checksum}")


if __name__ == "__main__":
    build()
