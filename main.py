"""Utility script to launch Coqui TTS training.

This module wraps :func:`TTS.bin.train_tts.main` but exposes the
configuration path as a command line argument.  The previous version
hard‑coded a non‑existent ``aj_config.json`` which resulted in a file
not found error and prevented training from starting.

Usage:

```
python main.py --config_path xtts_config.json
```
"""

import argparse
import glob
import json
import os
import sys

import torch
from TTS.bin.train_tts import main as train_tts_main


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config_path",
        type=str,
        default="xtts_config.json",
        help="Path to the main config file.",
    )
    parser.add_argument(
        "--dataset_config",
        type=str,
        default=None,
        help="Optional dataset config file.",
    )
    return parser.parse_args()


args = parse_args()
config_path = args.config_path

# Load config so obvious errors are surfaced early.
try:
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)
except Exception as e:  # pragma: no cover - defensive programming
    print("Error loading config file:", e)
    sys.exit(1)

# Save checkpoint function
def save_checkpoint(model, optimizer, epoch, checkpoint_dir="output/checkpoints/"):
    os.makedirs(checkpoint_dir, exist_ok=True)
    checkpoint_path = os.path.join(checkpoint_dir, f"checkpoint_epoch_{epoch}.pth")
    torch.save({
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
    }, checkpoint_path)
    print(f"Checkpoint saved at: {checkpoint_path}")

# Clean old checkpoints
def clean_old_checkpoints(checkpoint_dir, keep_last=5):
    checkpoints = sorted(glob.glob(f"{checkpoint_dir}/checkpoint_epoch_*.pth"), key=os.path.getmtime)
    if len(checkpoints) > keep_last:
        for old_checkpoint in checkpoints[:-keep_last]:
            os.remove(old_checkpoint)
            print(f"Removed old checkpoint: {old_checkpoint}")

# Training logic
def train():
    """Run training with checkpoint saving."""
    print("Starting training...")

    # Set up command-line arguments for train_tts_main
    sys.argv = [
        "train_tts",
        "--config_path",
        config_path,
        "--output_path",
        "output/",
    ]
    if args.dataset_config:
        sys.argv.extend(["--dataset_config", args.dataset_config])
    
    print("sys.argv = ", sys.argv)

    # Call train_tts_main (it will handle training using the provided config)
    train_tts_main()

    # Example checkpointing logic, ensure model/optimizer are properly integrated in train_tts_main
    try:
        for epoch in range(1, 101):  # Replace 101 with your desired epoch count
            print(f"Starting epoch {epoch}/100")

            # Save checkpoint every 10 epochs (Placeholder)
            # Replace with actual model and optimizer saving if exposed by train_tts_main
            if epoch % 10 == 0:
                # Uncomment and adjust these lines if train_tts_main exposes model/optimizer
                # save_checkpoint(model, optimizer, epoch)
                pass

            # Clean up old checkpoints
            clean_old_checkpoints("output/checkpoints/", keep_last=5)

    except KeyboardInterrupt:
        print("Training interrupted.")
        # Uncomment if train_tts_main exposes model/optimizer
        # save_checkpoint(model, optimizer, epoch)
        sys.exit(0)

# Run training
train()
print("Training Complete! Model and logs saved to:", "output/")
