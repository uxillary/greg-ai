"""Build Greg.exe from a clean 64-bit Windows environment using only public assets."""
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/windows"


def build():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise SystemExit("Use 64-bit Windows Python 3.12 with requirements/windows-build.txt.")
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
            "--noupx", "--name", "Greg", "--icon", str(ROOT / "website/favicon.ico"),
            "--paths", str(ROOT), "--distpath", str(ROOT / "dist"),
            "--workpath", str(BUILD), "--specpath", str(BUILD)]

    def include(path, folder):
        if not path.is_file() or path.resolve() != path.absolute():
            raise ValueError(f"Missing or redirected build input: {path}")
        args.extend(["--add-data", f"{path}:{folder}"])

    for item in runpy.run_path(str(ROOT / "scripts/package-studio.py"))["COMBINED"]:
        path = ROOT / item
        if path.suffix in (".svg", ".json") or item.startswith("requirements/"):
            include(path, Path(item).parent)
    for item in ("synth_qwen.py", "gregg/__init__.py", "gregg/qwen_worker.py", "gregg/references.py"):
        include(ROOT / item, Path("worker") / Path(item).parent)
    include(Path(sys.executable).parent / "uv.exe", ".")
    include(Path(sys.base_prefix) / "LICENSE.txt", "notices/python")
    for package in distributions():
        for file in package.files or []:
            if file.name.upper().startswith(("LICENSE", "NOTICE", "COPYING")) and ".dist-info/" in str(file):
                include(Path(package.locate_file(file)), Path("notices") / file.parent)
    subprocess.run([*args, str(ROOT / "scripts/windows-entry.py")], cwd=ROOT, check=True)
    exe = ROOT / "dist/Greg.exe"
    checksum = sha256(exe.read_bytes()).hexdigest()
    exe.with_suffix(".exe.sha256").write_text(f"{checksum}  Greg.exe\n", encoding="ascii")
    print(f"{exe}  {exe.stat().st_size:,} bytes  SHA256 {checksum}")


if __name__ == "__main__":
    build()
