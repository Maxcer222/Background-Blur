# Webcam Background Blur

A desktop app that blurs the background of your webcam video in real time. It first captures an image of the empty background, then treats everything that differs from it as the person.

## Requirements

- Windows (the camera is accessed through Windows Media Foundation)
- Python 3
- A webcam
- PySide6 and NumPy

## Installation

```bash
git clone https://github.com/Maxcer222/НАЗВАНИЕ.git
cd НАЗВАНИЕ
pip install PySide6 numpy
```

## Running

```bash
python main.py
```

## How to use

1. Click **Capture background** and step out of the frame. Capturing starts after 3 seconds.
2. Wait for the message "Background captured", then step back into the frame.
3. Click **Blur background**. Click it again to turn the blur off.

### Settings

- **Blur strength**: how strongly the background is blurred.
- **Mask sensitivity**: how much a pixel must differ from the background to count as the person. Higher values mean less is counted.

## How it works

1. The background is the average of 10 frames.
2. For each new frame, the app computes the difference from the background and builds a soft mask.
3. The frame is box-blurred twice.
4. The mask combines the sharp person with the blurred background.

Only NumPy is used for image processing.

## Limitations

- The camera must not move after the background is captured.
- Changes in lighting can break the mask, so capture the background again.
- Clothes with colors similar to the background may be blurred.

## Project files

| File | Purpose |
|---|---|
| `main.py` | starts the application |
| `UserInt.py` | user interface and frame processing loop |
| `blur.py` | background mask and blur |
| `camera.py` | webcam access through Windows Media Foundation |
