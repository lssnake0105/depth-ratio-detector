# Depth Ratio Detector

## Overview

Depth Ratio Detector is a small image-analysis tool for measuring circular pore radii from microscopy-style images and calculating the sample depth ratio `h / (r1 + r2)`. The project combines OpenCV-based circle detection, manual least-squares circle fitting, and a Tkinter GUI workflow for top/bottom surface image pairs. It was developed as an engineering utility for processing repeated sample images, saving representative radius measurements, and comparing depth-related geometric ratios.

The public version keeps the core scripts, configuration examples, representative images, and result samples. Raw image batches, local builds, virtual environments, and historical working copies are kept out of the GitHub-ready tree.

## My Role

I implemented and iterated the image-processing workflow, including circle detection parameter tuning, manual circle fitting for difficult images, and the depth-ratio calculator interface. I also organized the tool into reusable scripts, kept parameter presets for repeated experiments, and prepared representative outputs for review and portfolio presentation.

## Features

- Detect circular pores in grayscale images using OpenCV preprocessing and Hough circle detection.
- Fit circular boundaries manually from selected points with least-squares circle estimation.
- Calculate depth ratio from sample depth and upper/lower surface pore radii.
- Save annotated result images and circle radius data for later comparison.
- Keep parameter presets for different field widths and image conditions.

## Tech Stack

- Python 3
- OpenCV
- NumPy
- Pillow
- Matplotlib
- Pandas
- Tkinter
- Optional: tkinterDnD2 for drag-and-drop image loading
- MATLAB script for line intensity profile analysis

## Repository Structure

```text
depth-ratio-detector/
|-- README.md
|-- .gitignore
|-- LICENSE
|-- requirements.txt
|-- src/
|   |-- circle_detector_gui.py
|   |-- circle_detection_cli.py
|   |-- depth_ratio_calculator.py
|   |-- circle_detector_configs.json
|   `-- line_intensity_profile.m
|-- docs/
|   `-- original_design_prompt.md
|-- assets/
|   `-- sample_input.jpg
|-- results/
|   |-- Laser_179_result.jpg
|   |-- 检测程序截图单个孔.png
|   |-- sample_detected_bottom.jpg
|   |-- sample_circle_top.txt
|   `-- sample_circle_bottom.txt
|-- data/
|   `-- README.md
|-- models/
|   `-- README.md
`-- archive_local/
```

## Installation

Create a clean Python environment and install the dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On Linux or macOS, activate the environment with:

```bash
source .venv/bin/activate
```

## Usage

Run the GUI circle detector:

```bash
python src/circle_detector_gui.py
```

Run the depth-ratio calculator:

```bash
python src/depth_ratio_calculator.py
```

Run the command-line circle detector:

```bash
python src/circle_detection_cli.py path/to/image.tif --output results/output_circles.jpg --data results/circle_data.csv --min_radius 20 --max_radius 150 --param1 60 --param2 40
```

## Results

Representative result files are kept in `results/`. The newer result images below show the single-pore GUI workflow and an annotated detection output.

![Single-pore GUI workflow](results/检测程序截图单个孔.png)

![Annotated detection result](results/Laser_179_result.jpg)

Older sample files are also retained:

```text
results/sample_detected_bottom.jpg
results/sample_circle_top.txt
results/sample_circle_bottom.txt
```

## Data and Model Notes

The full raw image batches are not intended for GitHub upload. They are kept locally under `data/raw/`, which is excluded by `.gitignore`. The public repository keeps only small representative images and result files for demonstration.

This project does not depend on trained model weights. The `models/README.md` file is included to make that boundary explicit.

## Limitations

- The GUI scripts were originally developed as local engineering tools, so some interface text may need encoding cleanup before polished public release.
- Circle detection quality depends on illumination, contrast, field width calibration, and radius parameter tuning.
- Raw experiment images are excluded from the public repository, so full reproduction requires local access to the original data.
- The current public version preserves core functionality and representative outputs, while historical development versions are archived locally.

## License

The current version is prepared for academic and portfolio display. A formal open-source license should be confirmed before public release.
