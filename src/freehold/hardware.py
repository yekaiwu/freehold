"""Hardware detection and model-fit verdicts.

Design rule: never recommend a model that will swap. A smaller model at
40 tok/s beats a flagship at 2 tok/s with the fan screaming, and a user
who downloads 37GB only to watch it crawl will uninstall everything.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Hardware:
    os: str
    os_version: str
    arch: str
    cpu: str
    cpu_cores: int
    ram_gb: float
    gpu: str | None = None
    vram_gb: float | None = None
    unified_memory: bool = False
    backend: str = "cpu"  # metal | cuda | rocm | vulkan | cpu

    @property
    def usable_memory_gb(self) -> float:
        """Memory a model can actually live in.

        Apple Silicon: unified memory, but macOS + apps need their share,
        so we budget ~75%. Discrete GPU: VRAM. CPU-only: ~60% of RAM,
        because the OS and browser still have to exist.
        """
        if self.unified_memory:
            return round(self.ram_gb * 0.75, 1)
        if self.vram_gb:
            return round(self.vram_gb * 0.92, 1)
        return round(self.ram_gb * 0.6, 1)

    def label(self) -> str:
        mem = f"{self.ram_gb:.0f}GB RAM"
        if self.unified_memory:
            mem = f"{self.ram_gb:.0f}GB unified memory"
        gpu = f", {self.gpu}" + (f" {self.vram_gb:.0f}GB VRAM" if self.vram_gb else "") if self.gpu else ""
        return f"{self.cpu} · {mem}{gpu} · {self.os} {self.os_version}".strip()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["usable_memory_gb"] = self.usable_memory_gb
        d["label"] = self.label()
        return d


def _run(cmd: list[str], timeout: int = 8) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except Exception:
        return ""


def _ram_gb() -> float:
    system = platform.system()
    if system == "Darwin":
        out = _run(["sysctl", "-n", "hw.memsize"])
        if out.isdigit():
            return int(out) / 1024**3
    if system == "Linux":
        try:
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) / 1024**2
        except OSError:
            pass
    if system == "Windows":
        out = _run(["powershell", "-NoProfile", "-Command",
                    "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"])
        if out.isdigit():
            return int(out) / 1024**3
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
    except (ValueError, OSError, AttributeError):
        return 0.0


def _cpu_name() -> str:
    system = platform.system()
    if system == "Darwin":
        return _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.machine()
    if system == "Linux":
        try:
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    if system == "Windows":
        out = _run(["powershell", "-NoProfile", "-Command",
                    "(Get-CimInstance Win32_Processor).Name"])
        if out:
            return out.splitlines()[0].strip()
    return platform.processor() or platform.machine()


def _gpu() -> tuple[str | None, float | None, str]:
    """Return (gpu name, vram GB, backend)."""
    if shutil.which("nvidia-smi"):
        out = _run(["nvidia-smi", "--query-gpu=name,memory.total",
                    "--format=csv,noheader,nounits"])
        if out:
            name, _, mib = out.splitlines()[0].partition(",")
            try:
                return name.strip(), int(mib.strip()) / 1024, "cuda"
            except ValueError:
                return name.strip(), None, "cuda"
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        chip = _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or "Apple Silicon"
        return chip, None, "metal"
    if shutil.which("rocm-smi"):
        out = _run(["rocm-smi", "--showproductname", "--showmeminfo", "vram"])
        if out:
            m = re.search(r"Card series:\s*(.+)", out)
            v = re.search(r"Total Memory \(B\):\s*(\d+)", out)
            return (m.group(1).strip() if m else "AMD GPU",
                    int(v.group(1)) / 1024**3 if v else None, "rocm")
    return None, None, "cpu"


def detect() -> Hardware:
    system = platform.system()
    gpu, vram, backend = _gpu()
    unified = system == "Darwin" and platform.machine() == "arm64"
    return Hardware(
        os={"Darwin": "macOS"}.get(system, system),
        os_version=platform.mac_ver()[0] if system == "Darwin" else platform.release(),
        arch=platform.machine(),
        cpu=_cpu_name(),
        cpu_cores=os.cpu_count() or 0,
        ram_gb=round(_ram_gb(), 1),
        gpu=gpu,
        vram_gb=round(vram, 1) if vram else None,
        unified_memory=unified,
        backend=backend,
    )


def load_catalog() -> list[dict]:
    path = Path(__file__).with_name("models.json")
    return json.loads(path.read_text())["models"]


@dataclass
class Verdict:
    model: dict
    fits: bool
    headroom_gb: float
    note: str = field(default="")

    def to_dict(self) -> dict:
        return {"model": self.model, "fits": self.fits,
                "headroom_gb": self.headroom_gb, "note": self.note}


def verdicts(hw: Hardware, catalog: list[dict] | None = None) -> list[Verdict]:
    usable = hw.usable_memory_gb
    out = []
    for model in catalog or load_catalog():
        headroom = round(usable - model["min_memory_gb"], 1)
        fits = headroom >= 0
        note = ""
        if not fits and model.get("llamacpp_note") and hw.ram_gb >= 32:
            note = ("Does not fit via Ollama, but the llama.cpp SSD-offload "
                    "path may work on this machine — see model notes.")
        out.append(Verdict(model=model, fits=fits, headroom_gb=headroom, note=note))
    return out


def recommend(hw: Hardware, catalog: list[dict] | None = None) -> Verdict | None:
    """Largest model that fits with headroom. Catalog is ordered big→small."""
    for v in verdicts(hw, catalog):
        if v.fits:
            return v
    return None
