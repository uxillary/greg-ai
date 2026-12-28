"""Optional, per-user Speak installation for the standalone Windows app."""
from pathlib import Path
import sys

from PySide6.QtCore import QIODevice, QProcess, QProcessEnvironment, Qt
from PySide6.QtWidgets import QMessageBox, QProgressDialog, QPushButton

from gregg.speech.core import ROOT, MODELS, discover_models


def install_steps(bundle, root):
    runtime = root / ".venv-qwen3"
    python = str(runtime / "Scripts/python.exe")
    pip = [python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    install = pip + ["install", "--no-cache-dir", "--no-input"]
    yield "Preparing the private speech runtime", [
        str(bundle / "uv.exe"), "venv", "--no-config", "--no-project", "--managed-python",
        "--python", "3.12.12", "--seed", "--allow-existing", str(runtime)]
    yield "Downloading NVIDIA speech libraries", install + [
        "torch==2.8.0", "torchaudio==2.8.0", "--index-url", "https://download.pytorch.org/whl/cu126"]
    yield "Installing Qwen3-TTS", install + [
        "-r", str(bundle / "requirements/qwen.txt"),
        "-c", str(bundle / "requirements/constraints-qwen-win-py312.txt")]
    yield "Checking installed packages", pip + ["check"]
    yield "Checking NVIDIA GPU support", [python, "-I", "-c",
        "import torch, torchaudio; from qwen_tts import Qwen3TTSModel; "
        "assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(), 'CUDA and BF16 required'"]
    model = MODELS[0]
    yield "Downloading the 2.5 GB voice model", [python, "-I", "-c",
        "import sys; from huggingface_hub import snapshot_download; "
        "snapshot_download(sys.argv[1], revision=sys.argv[2], local_dir=sys.argv[3])",
        model.model_id, model.revision, str(root / ".hf-cache/gregg-models" / model.revision)]


class SpeechSetup(QPushButton):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.log = ROOT / "speak-setup.log"
        self.clicked.connect(self.begin)
        self.update_models()

    def update_models(self):
        page = self.page
        page.models = discover_models() if (ROOT / ".venv-qwen3/Scripts/python.exe").is_file() else []
        page.model.clear()
        page.model.addItems([model.name for model in page.models])
        page.model.setVisible(bool(page.models))
        self.setText("Repair Speak" if page.models else "Set up Speak")

    def begin(self):
        reply = QMessageBox.question(self.page, "Set up Speak",
            "Speech generation needs an NVIDIA GPU with CUDA and BF16 support. "
            "Download several GB of software and the 2.5 GB Qwen3-TTS model?\n\n"
            "Greg installs these for your account only. Your recordings stay on your PC.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.steps = list(install_steps(Path(sys._MEIPASS), ROOT))
        self.index = 0
        self.dialog = QProgressDialog("Preparing Speak", "Cancel", 0, 0, self.page)
        self.dialog.setWindowTitle("Greg · Speak")
        self.dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.dialog.setMinimumWidth(390)
        self.dialog.setMinimumDuration(0)
        self.job = QProcess(self.dialog)
        self.job.setWorkingDirectory(str(ROOT))
        env = QProcessEnvironment.systemEnvironment()
        for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
            env.remove(key)
        env.insert("UV_PYTHON_INSTALL_DIR", str(ROOT / "python"))
        env.insert("UV_PYTHON_BIN_DIR", str(ROOT / "bin"))
        env.insert("UV_CACHE_DIR", str(ROOT / "cache"))
        env.insert("HF_HOME", str(ROOT / ".hf-cache"))
        env.insert("HF_HUB_DISABLE_TELEMETRY", "1")
        self.job.setProcessEnvironment(env)
        self.job.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.job.finished.connect(self.finished)
        self.job.errorOccurred.connect(self.error)
        self.dialog.canceled.connect(self.job.kill)
        self.dialog.show()
        self.start_step()

    def start_step(self):
        label, cmd = self.steps[self.index]
        self.dialog.setLabelText(f"{self.index + 1} / {len(self.steps)}    {label}…")
        self.job.setStandardOutputFile(str(self.log), QIODevice.OpenModeFlag.Append if self.index
                                       else QIODevice.OpenModeFlag.Truncate)
        self.job.start(cmd[0], cmd[1:])

    def error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.finished(-1)

    def finished(self, code):
        if not code and not self.dialog.wasCanceled() and self.index + 1 < len(self.steps):
            self.index += 1
            self.start_step()
            return
        cancelled = self.dialog.wasCanceled()
        self.dialog.hide()
        self.dialog.deleteLater()
        self.update_models()
        self.page.reload()
        if cancelled:
            self.page.status.setText("Setup cancelled. You can retry later.")
        elif code or not self.page.models:
            QMessageBox.warning(self.page, "Speak setup incomplete",
                f"{self.steps[self.index][0]} failed. You can retry setup.\n\nDetails in {self.log}")
        else:
            self.page.status.setText("Speak is ready. Choose an accepted 1–30 second take to get started.")
