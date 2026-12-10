import argparse
import os
from TTS.api import TTS

def main():
    parser = argparse.ArgumentParser(
        description="Synthesize speech with a reference voice clip using a pretrained XTTS model."
    )
    parser.add_argument("--text", required=True, help="Text to synthesize")
    parser.add_argument(
        "--speaker_wav",
        required=True,
        help="Path to a reference WAV file of the target speaker",
    )
    parser.add_argument(
        "--output",
        default="output/xtts_sample.wav",
        help="Path to save the generated WAV file",
    )
    parser.add_argument(
        "--model",
        default="tts_models/multilingual/multi-dataset/xtts_v2",
        help="Name of the pretrained XTTS model",
    )
    args = parser.parse_args()

    tts = TTS(model_name=args.model)
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    tts.tts_to_file(text=args.text, speaker_wav=args.speaker_wav, file_path=args.output)
    print(f"Saved synthesized audio to {args.output}")

if __name__ == "__main__":
    main()
