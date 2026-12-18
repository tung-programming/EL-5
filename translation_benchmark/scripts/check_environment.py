import platform
import subprocess
import sys
from importlib.metadata import version

import psutil
import torch

from ..common import arguments, dump
from ..models.nllb import inspect_files


def environment(a):
    cuda = torch.cuda.is_available()
    ram = psutil.virtual_memory()
    info = dict(os=platform.platform(), python=platform.python_version(), device=a.device,
                precision=a.precision, cuda_available=cuda, cuda_runtime=torch.version.cuda,
                ram_mb=ram.total / 2**20, available_ram_mb=ram.available / 2**20,
                **{p: version(p) for p in ("torch", "transformers", "sacrebleu", "scikit-learn",
                                          "openpyxl", "psutil", "matplotlib", "numpy")})
    if cuda:
        free, total = torch.cuda.mem_get_info()
        x = torch.ones(3, 3, device="cuda", dtype=torch.float16)
        info.update(gpu=torch.cuda.get_device_name(), vram_mb=total / 2**20,
                    free_vram_mb=free / 2**20, cuda_matmul_ok=bool(((x @ x) == 3).all()))
        if not info["cuda_matmul_ok"]:
            raise RuntimeError("CUDA computation failed.")
    elif a.device == "cuda":
        raise RuntimeError(f"CUDA unavailable with torch {torch.__version__}. See README troubleshooting.")
    return info


if __name__ == "__main__":
    a = arguments(True)
    subprocess.run([sys.executable, "-m", "pip", "check"], check=True)
    info = environment(a) | inspect_files(a.model_path)
    dump(a.output_dir / "environment.json", info)
    print(info)
