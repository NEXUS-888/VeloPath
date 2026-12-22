"""
VeloPath AI - Cross-Platform Application Launcher
Handles dependency checks, GPU CUDA acceleration setup, model weights verification,
and server startup cleanly without shell/batch script parser limitations.
"""

import sys
import os
import subprocess
import argparse

repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

def get_local_ip() -> str:
    """Finds machine local IPv4 address."""
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def nvidia_gpu_name() -> str:
    """Name of the NVIDIA card in this computer, "" if there is none (works before PyTorch is installed)."""
    for cmd in (["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"]):
        try:
            out = subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        for line in out.splitlines():
            if "nvidia" in line.lower() or cmd[0] == "nvidia-smi" and line.strip():
                return line.strip()
    return ""


def cuda_works() -> bool:
    """Whether PyTorch can compute on the GPU. Runs in its own process, so a fresh install needs no restart."""
    test = "import torch; assert torch.cuda.is_available(); torch.zeros(1, device='cuda') + 1"
    return subprocess.call([sys.executable, "-c", test], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0


def ensure_gpu_torch() -> None:
    """Installs the CUDA build of PyTorch if this computer has an NVIDIA card that isn't usable yet."""
    gpu = nvidia_gpu_name()
    if not gpu:
        print("[VeloPath AI] No NVIDIA GPU in this computer; running on the CPU.")
        return
    if cuda_works():
        print(f"[VeloPath AI] GPU ready: {gpu}")
        return
    # RTX 50 cards need cu128; cu126 covers every older card. Both have builds for Python 3.10 to 3.14.
    index = "cu128" if "RTX 50" in gpu else "cu126"
    print(f"[VeloPath AI] {gpu} found. Installing PyTorch with CUDA ({index}), about 2.5 GB the first time...")
    try:
        # force-reinstall: pip otherwise keeps an installed CPU build of the same or a newer version
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--force-reinstall", "torch", "torchvision",
                               "--index-url", f"https://download.pytorch.org/whl/{index}"])
    except subprocess.CalledProcessError as e:
        print(f"[VeloPath AI] The GPU install failed ({e}); running on the CPU.")
        return
    if cuda_works():
        print(f"[VeloPath AI] GPU ready: {gpu}")
    else:
        print("[VeloPath AI] PyTorch is installed but the GPU doesn't respond. Update the NVIDIA driver "
              "(nvidia.com/drivers) and start again; running on the CPU for now.")


def check_requirements():
    """Installs required packages if missing."""
    req_file = os.path.join(os.path.dirname(__file__), "..", "requirements.txt")
    if os.path.exists(req_file):
        try:
            import fastapi
            import uvicorn
            import cv2
            import ultralytics
            import scipy
            import imageio
            import imageio_ffmpeg
            import multipart
        except ImportError:
            print("[VeloPath AI] Installing dependencies from requirements.txt...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", req_file])

def check_and_free_port(port: int) -> int:
    """
    Checks if target port is occupied.
    A previous VeloPath instance is stopped and its port reused; any other program is left alone
    and the next free port is used.
    """
    import socket
    def in_use(p):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(('127.0.0.1', p)) == 0

    if not in_use(port):
        return port

    print(f"\n[VeloPath AI] Port {port} is already in use by another process.")

    # Check if existing process is already VeloPath
    is_velopath = False
    try:
        import urllib.request, json
        req = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
        data = json.loads(req.read().decode())
        is_velopath = data.get("app") == "VeloPath AI"
    except Exception:
        pass

    # Terminate the previous VeloPath instance holding the port on Windows
    try:
        lines = subprocess.check_output("netstat -ano | findstr LISTENING", shell=True, text=True).splitlines() if is_velopath else []
        for line in lines:
            parts = line.split()
            if len(parts) >= 5 and parts[1].endswith(f":{port}"):
                pid = int(parts[-1])
                if pid != os.getpid():
                    print(f"[*] Releasing port {port} (stopping previous instance PID {pid})...")
                    subprocess.run(f"taskkill /F /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    import time
                    time.sleep(1)
    except Exception:
        pass

    if not in_use(port):
        print(f"[*] Port {port} is now free!")
        return port

    # If still in use, automatically pick next available port (e.g. 8001, 8002)
    for next_p in range(port + 1, port + 20):
        if not in_use(next_p):
            print(f"[*] Redirecting server to free port {next_p}...")
            return next_p

    return port

def main():
    parser = argparse.ArgumentParser(description="VeloPath AI Launcher")
    parser.add_argument("--gpu", action="store_true", help="Ensure NVIDIA CUDA GPU acceleration is enabled")
    parser.add_argument("--host", default="0.0.0.0", help="Host interface (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("         VeloPath AI - Pitch Tracking & Strike Zone")
    print("=" * 60 + "\n")

    # 1. Port Availability Check & Auto-Release
    active_port = check_and_free_port(args.port)

    # 2. GPU Check
    if args.gpu:
        ensure_gpu_torch()

    # 3. Dependencies
    check_requirements()

    # 4. Model Weights Resolution
    from velopath.model_manager import resolve_model_path, resolve_small_model_path, get_acceleration_device
    model_path = resolve_model_path(auto_download=True)
    small_model_path = resolve_small_model_path(auto_download=True)
    device_id, device_name = get_acceleration_device()

    print(f"[*] Primary Model:       {model_path}")
    if small_model_path:
        print(f"[*] Fast Scan Model:     {small_model_path}")
    print(f"[*] Compute Device:      {device_name}")
    if device_id == "cpu" and not args.gpu and nvidia_gpu_name():
        print("[*] This computer has an NVIDIA GPU that is not in use. Start with gpu.bat to set it up.")
    # friend's GPU worker: connect_remote prints whether it is used; the tracker connects again on first upload
    from velopath.remote_gpu import connect_remote
    connect_remote(os.path.join(repo_root, "gpu_worker.json"))

    local_ip = get_local_ip()
    print("\n" + "-" * 60)
    print(f"  Web Interface (Local):   http://localhost:{active_port}")
    print(f"  Web Interface (Network): http://{local_ip}:{active_port}")
    print("-" * 60 + "\n")

    # 5. Start Server; the models load meanwhile so the first pitch doesn't wait for them
    import threading
    from velopath.pipeline import warm_up
    threading.Thread(target=warm_up, daemon=True).start()
    import uvicorn
    try:
        uvicorn.run("velopath.server:app", host=args.host, port=active_port, reload=False)
    except Exception as e:
        print(f"\n[VeloPath AI Error] Server terminated: {e}")

if __name__ == "__main__":
    main()
