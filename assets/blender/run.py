"""Runs a build script in Blender, a few at a time, so parallel builds never swamp the PC.

    py -3 run.py gardens.py --only Gloopling,Sprout --draft
    py -3 run.py gardens.py --only Gloopling
    py -3 run.py gardens.py --pack

First come, first served. Waits for a free slot (SLOTS at once) and for enough free memory before starting.
"""

import ctypes
import os
import subprocess
import sys
import time

BLENDER = r"G:\Program Files (x86)\blender.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
LOCKS = os.path.join(HERE, "out", ".slots")
QUEUE = os.path.join(LOCKS, "queue")
SLOTS = 4
MIN_FREE_GB = 1.8


class Mem(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "avail", "tp", "ap", "tv", "av", "ex")]


def drop(path):
    """Delete a lock file. Another build may be reading it this instant (Windows refuses), so try a few times."""
    for _ in range(20):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            time.sleep(0.05)


def free_gb():
    m = Mem()
    m.len = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2**30


def alive(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259


def take():
    os.makedirs(QUEUE, exist_ok=True)
    t0 = time.time()
    ticket = "%020d_%d" % (time.time_ns(), os.getpid())
    open(os.path.join(QUEUE, ticket), "w").close()
    try:
        return wait_turn(ticket, t0)
    finally:
        drop(os.path.join(QUEUE, ticket))


def first_in_line(ticket):
    for name in sorted(os.listdir(QUEUE)):
        if name == ticket:
            return True
        if alive(int(name.split("_")[1])):
            return False
        try:  # left behind by a killed build
            drop(os.path.join(QUEUE, name))
        except OSError:
            pass
    return True


def wait_turn(ticket, t0):
    while True:
        if not first_in_line(ticket):
            time.sleep(0.5)
            continue
        for i in range(SLOTS):
            p = os.path.join(LOCKS, str(i))
            try:
                fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                try:  # a slot left behind by a killed build is free again
                    pid = int(open(p).read() or 0)
                    if (pid and not alive(pid)) or (not pid and time.time() - os.path.getmtime(p) > 10):
                        drop(p)
                except (OSError, ValueError):
                    pass
                continue
            if free_gb() < MIN_FREE_GB:
                os.close(fd)
                drop(p)
                break
            # one start at a time: the last build must have claimed its memory before the next checks
            last = os.path.join(LOCKS, "last_start")
            if os.path.exists(last) and time.time() - os.path.getmtime(last) < 4:
                os.close(fd)
                drop(p)
                break
            open(last, "w").close()
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return p, time.time() - t0
        time.sleep(1.0)


def main():
    script = os.path.join(HERE, sys.argv[1])
    slot, waited = take()
    try:
        t = time.time()
        r = subprocess.run(
            [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python", script, "--", *sys.argv[2:]],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=540,
        )
        text = r.stdout + "\n" + r.stderr
        keep = [l for l in text.splitlines() if l.startswith("KIT")]
        print("\n".join(keep))
        if r.returncode != 0:
            i = text.rfind("Traceback")
            print(text[i:][:3500] if i >= 0 else text[-2500:])
        print(f"exit {r.returncode}, queued {waited:.0f}s, ran {time.time() - t:.0f}s")
        return r.returncode
    finally:
        try:
            drop(slot)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
