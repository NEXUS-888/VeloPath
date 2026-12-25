# VeloPath AI ⚡⚾
> **Computer Vision Baseball & Cricket Pitch Trajectory Tracking, Statcast 3D Visuals & Automated Strike Zone System**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)]()
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)]()
[![PyTorch](https://img.shields.io/badge/PyTorch-CUDA%20%2F%20CPU-EE4C2C.svg)]()
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

VeloPath is an end-to-end computer vision engine and web platform that analyzes baseball, softball, and cricket pitch videos. It detects the airborne ball, calculates release velocity and flight kinematics with air drag, renders broadcast-style trajectory streamlines, and evaluates Automated Ball-Strike (ABS) strike zone calls.

<p align="center">
  <img src="docs/demo.gif" alt="VeloPath tracking a live outdoor pitch with a cyan Statcast 3D trajectory arc" width="680">
</p>

---

## 🌟 Key Features

### Speed, path and break
- **Ball path**: found with YOLO and followed from release to catch, then drawn on the video in cyan, gold, violet or green. Works from any side, with a handheld phone, in slow motion and in 4K. If no path looks like a pitch it says so instead of guessing. Hardest cases: a very small ball, a brown ball, or a white ball against a white wall. If the drawn path misses the first part of the flight, the speed reads too high. If the clip has several pitches, mark one with Set start / Set end.
- **Speed**: at release and at the plate, in mph and km/h, with air drag for the ball in use (baseball, softball, cricket, tennis) and its margin of error. Timing is in whole frames, so film at 60 fps or more; slow-motion clips can be given their real frame rate.
- **3D measurement**: tap home plate and the pitching rubber once to get speed, spin break and the pitch name from a 3D fit, and the call exactly over the plate. Without the taps, break is a rough on-screen estimate and the pitch is not named.
- **Distances**: baseball 60.5 ft, cricket 58 ft, Little League 46 ft, softball 43 ft, backyard 35 ft, or your own.

The 3D measurement has been checked against simulated pitches only, not yet against a radar gun.

### ⚖️ Automated Ball-Strike (ABS) Umpire & Direct Drag & Drop
- **Broadcast K-Zone Overlay**: Semi-transparent strike zone box with 1px anti-aliased borders, corner brackets, and 3x3 inner grid.
- **Direct Drag & Drop Positioning**: Click and drag the strike zone directly on the video screen to align it perfectly over home plate, stumps, or a practice net. Resize with corner handles.
- **Instant 1-Second Re-Rendering**: Change the strike zone position or graphic theme and re-render without re-running full YOLO ball detection.

### 🎥 Multi-Perspective & Multi-Ball Support
- **Camera Perspectives**:
  - **Behind Bowler / Pitcher POV**: Optimized for smartphone practice recordings behind the mound.
  - **MLB Broadcast Center-Field**: Tuned for TV broadcast cameras behind the pitcher looking towards home plate.
  - **Behind Home Plate**: Tuned for umpire/catcher perspective looking out to the mound.
- **Ball Types**:
  - **Regulation Baseball**: White leather with red stitching.
  - **Tennis / Cricket Ball**: High-visibility optic-yellow/neon green tennis and wind balls.

### 🚀 Self-Healing Cross-Platform Architecture
- **Self-Healing Model Manager**: Zero manual setup. The 114 MB YOLO detection model is packaged in the repository (`models/weights_parts/`) and auto-reassembles in 0.3 seconds on first launch.
- **NVIDIA GPU**: `gpu.bat` finds the card, installs the PyTorch build that fits it, and checks that it can really compute. If the GPU fails during a clip, the CPU finishes it.
- **CPU**: works on any computer, only slower. Set `VELOPATH_DEVICE=cpu` to force it. `python check_gpu.py` says what will be used.
- **GPU on another computer**: see `worker/README.txt`. If it cannot be reached, or has an older version, this computer does the work.
- **Action-Window Trimming**: Fast video export that clips idle walking and outputs a tight pitch highlight reel.

---

## 📁 Repository Structure

```text
VeloPath/
├── velopath/                  # Core Computer Vision & Physics Engine
│   ├── launcher.py            # Cross-platform application launcher & GPU detector
│   ├── model_manager.py       # Self-healing weights manager & hardware selector
│   ├── physics.py             # Velocity (MPH/km/h), flight time & pitch break
│   ├── strike_zone.py         # Automated Ball-Strike (ABS) strike zone engine
│   ├── tracker.py             # Finds the ball: detection, camera motion, path selection, refinement
│   ├── renderer.py            # Statcast 3D streamline, HUD card & video encoder
│   ├── pipeline.py            # End-to-end video processing & instant re-renderer
│   └── server.py              # FastAPI server & streaming video backend
│
├── static/                    # Dark-Theme Frontend Web Dashboard
│   ├── index.html             # Video player & interactive strike zone UI
│   ├── style.css              # Custom styles & HUD overlays
│   └── app.js                 # Video controller, on-screen drag/resize & telemetry
│
├── models/                    # Deep Learning Model Weights
│   ├── README.md              # Weight specifications and download instructions
│   └── weights_parts/         # Repository-packaged split weights (auto-reassembled)
│       ├── ball_trackingv4.pt.part1
│       └── ball_trackingv4.pt.part2
│
├── tests/                     # Automated Test Suites
│   ├── test_physics.py        # Velocity, break, and flight time verification
│   ├── test_strike_zone.py    # ABS strike calling & edge buffer tests
│   └── test_tracker.py        # Path selection, refinement, interpolation
│
├── gpu.bat                    # One-click Windows NVIDIA GPU Launcher
├── run_gpu.bat                # Windows NVIDIA GPU Launcher
├── run.bat                    # One-click Windows CPU Launcher
├── run.sh                     # One-click Unix / macOS / Linux Launcher
├── Dockerfile                 # Multi-stage production container image
├── docker-compose.yml         # Container compose definition (optional GPU passthrough)
└── requirements.txt           # Python dependencies
```

---

## 🚀 Quick Start

### Option A: Windows with NVIDIA GPU (Fastest)

Double-click **`gpu.bat`** or **`run_gpu.bat`** (or run from PowerShell / Command Prompt):
```cmd
git clone https://github.com/NEXUS-888/VeloPath.git
cd VeloPath
.\run_gpu.bat
```
*The launcher automatically installs PyTorch with CUDA (Python 3.10 to 3.14), reassembles the model weights, and starts the server on `http://localhost:8000`.*

---

### Option B: Windows CPU

Double-click **`run.bat`**:
```cmd
git clone https://github.com/NEXUS-888/VeloPath.git
cd VeloPath
.\run.bat
```

---

### Option C: macOS / Linux

Run the Unix launcher:
```bash
git clone https://github.com/NEXUS-888/VeloPath.git
cd VeloPath
chmod +x run.sh
./run.sh
```

---

### Option D: Docker Container

```bash
docker compose up --build
```
Open **http://localhost:8000** in your browser!

---

## 🧪 Running Automated Tests

VeloPath comes with a comprehensive test suite verifying kinematics math, strike zone geometries, and trajectory smoothing algorithms:

```bash
python -m pytest tests/ -v
```

---

## 📡 API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the web dashboard application. |
| `GET` | `/api/health` | Health check endpoint returning server status and compute device. |
| `GET` | `/api/sample` | Runs Pitch Lab analysis on the built-in demo pitch video. |
| `POST` | `/api/process` | Uploads and processes a new pitch video (`multipart/form-data`). |
| `POST` | `/api/rerender` | Re-renders video with updated strike zone position or graphic theme in ~1s. |
| `GET` | `/api/video/{filename}` | Streams processed web-compatible H.264 MP4 videos with range requests. |

---

## 📄 License

Distributed under the **MIT License**.
