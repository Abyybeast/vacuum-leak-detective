"""Machine resources: total RAM and a safe default worker count for parallel jobs.

`--workers auto` uses `auto_workers()` so a batch run never takes the whole machine:
it leaves one core free and keeps total worker memory under the RAM that is left after
a fixed reserve for the OS and other apps. Standard library only (no psutil).
"""

import ctypes
import os
import sys

# Rough peak memory of one worker process (numpy + scipy + pandas + one scenario).
# TODO: measure in Phase 2 and update; this is an estimate, not a measured value.
PER_WORKER_MB = 400
# RAM kept free for the OS, the browser, Syncthing and so on.
RESERVE_GB = 4.0


def total_ram_bytes() -> int | None:
    """Total physical RAM in bytes, or None if it cannot be read."""
    try:
        if sys.platform == "win32":

            class MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            status = MemoryStatusEx()
            status.dwLength = ctypes.sizeof(MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
            return None
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, OSError, ValueError):
        return None


def auto_workers(per_worker_mb: int = PER_WORKER_MB, reserve_gb: float = RESERVE_GB) -> int:
    """Worker count: CPU count minus one, capped by (RAM - reserve) / per-worker memory."""
    cpu_limit = max(1, (os.cpu_count() or 1) - 1)
    ram = total_ram_bytes()
    if ram is None:
        return cpu_limit
    usable = ram - reserve_gb * 1024**3
    ram_limit = max(1, int(usable // (per_worker_mb * 1024**2)))
    return min(cpu_limit, ram_limit)


def resolve_workers(value: str | int) -> int:
    """Turn a `--workers` value ('auto' or a positive integer) into a worker count."""
    if str(value).lower() == "auto":
        return auto_workers()
    n = int(value)
    if n < 1:
        raise ValueError("workers must be 'auto' or a positive integer")
    return n
