"""One offline Whisper process per export, using the existing optional ASR environment."""
import json
from pathlib import Path
import sys


def main():
    import numpy as np
    import torch
    import whisper

    # Pass a local file, never a model name that could trigger a download.
    model = whisper.load_model(str(Path(sys.argv[1])))
    results = {}
    for key, path in json.loads(sys.stdin.buffer.read()).items():
        samples = whisper.load_audio(path)
        audio = np.pad(samples * (.65 / max(.001, np.max(np.abs(samples)))), (5600, 8000))
        result = model.transcribe(audio, language="en", temperature=0, fp16=torch.cuda.is_available(),
                                  condition_on_previous_text=False)
        results[key] = result["text"].strip()
    print(json.dumps(results))


if __name__ == "__main__":
    main()
