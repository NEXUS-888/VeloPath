"""Says what VeloPath will run on in this Python environment, and what to do if the GPU isn't used."""
from velopath.launcher import cuda_works, nvidia_gpu_name


def main():
    gpu = nvidia_gpu_name()
    print(f"NVIDIA GPU in this computer:  {gpu or 'none'}")
    try:
        import torch
        print(f"PyTorch:                      {torch.__version__}")
    except ImportError:
        print("PyTorch:                      not installed")
    from velopath.model_manager import get_acceleration_device
    print(f"VeloPath runs on:             {get_acceleration_device()[1]}")
    if gpu and not cuda_works():
        print("\nThe GPU is not in use. Run gpu.bat: it installs PyTorch with CUDA for this card.")
        print("If it still isn't used, update the driver (nvidia.com/drivers) and plug the laptop in.")


if __name__ == "__main__":
    main()
