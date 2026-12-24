#!/usr/bin/env python3
"""守护盯盘子进程；单实例、退出重启、主动停止不复活。"""
import fcntl
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def terminate_group(child, grace=5):
    """只清理本次启动的进程组，包括父进程已退出的后代。"""
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError:
        child.wait()
        return
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        child.poll()
        try:
            os.killpg(child.pid, 0)
        except ProcessLookupError:
            child.wait()
            return
        time.sleep(.05)
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait()


def supervise(command, runtime, deadline, retry_seconds=10, stop=None):
    runtime = Path(runtime)
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / 'logs').mkdir(exist_ok=True)
    stop = stop or threading.Event()
    with (runtime / 'supervisor.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        pid_file = runtime / 'supervisor.pid'
        pid_file.write_text(str(os.getpid()))
        old_handlers = {}
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGTERM, signal.SIGINT):
                old_handlers[sig] = signal.signal(sig, lambda *_: stop.set())
        try:
            with (runtime / 'logs' / 'supervisor.log').open('a', buffering=1) as log:
                def record(message):
                    log.write(f'[{datetime.now().isoformat(timespec="seconds")}] {message}\n')
                while not stop.is_set() and datetime.now() < deadline:
                    child = None
                    try:
                        child = subprocess.Popen(command, cwd=ROOT, stdout=log,
                                                 stderr=subprocess.STDOUT, start_new_session=True)
                        record(f'start pid={child.pid}')
                        while child.poll() is None:
                            if stop.wait(0.2) or datetime.now() >= deadline:
                                break
                        if child.poll() is not None:
                            record(f'exit pid={child.pid} rc={child.returncode}')
                    except OSError as exc:
                        record(f'start failed: {exc}')
                    finally:
                        if child is not None:
                            terminate_group(child)
                    if stop.is_set() or datetime.now() >= deadline:
                        break
                    record(f'restart after {retry_seconds}s')
                    stop.wait(retry_seconds)
                record('stopped')
        finally:
            pid_file.unlink(missing_ok=True)
            for sig, handler in old_handlers.items():
                signal.signal(sig, handler)
    return 0


if __name__ == '__main__':
    (ROOT / 'tmp').mkdir(exist_ok=True)
    os.environ['TMPDIR'] = str(ROOT / 'tmp')
    now = datetime.now()
    deadline = now.replace(hour=15, minute=20, second=0, microsecond=0)
    command = ['xvfb-run', '-a', '-s', '-screen 0 1440x900x24', sys.executable,
               str(ROOT / 'scripts/monitor/core/monitor_poll.py'), '60']
    sys.exit(supervise(command, ROOT / 'runtime', deadline))
