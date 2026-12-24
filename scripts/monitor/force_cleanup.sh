#!/usr/bin/env bash
# 先停止守护，再停止该项目记录的轮询 PID，禁止模式匹配终止。
set -eu
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
export MONITOR_RUNTIME_DIR="${MONITOR_RUNTIME_DIR:-$PROJECT_ROOT/runtime}"
python3 - "$PROJECT_ROOT" <<'PY'
import os
import signal
import sys
import time
from pathlib import Path
root = Path(sys.argv[1])
runtime = Path(os.environ['MONITOR_RUNTIME_DIR'])
for name, script in [('supervisor', 'supervisor.py'), ('monitor', 'monitor_poll.py')]:
    path = runtime / f'{name}.pid'
    if not path.exists():
        continue
    pid = int(path.read_text())
    proc = Path('/proc') / str(pid)
    try:
        args = (proc / 'cmdline').read_bytes().replace(b'\0', b' ').decode()
        cwd = (proc / 'cwd').resolve()
        if proc.stat().st_uid != os.getuid() or cwd != root or f'core/{script}' not in args:
            raise RuntimeError(f'PID {pid} 与项目不匹配，拒绝停止')
        os.kill(pid, signal.SIGTERM)
        for _ in range(100):
            if not proc.exists():
                break
            time.sleep(.1)
        else:
            raise RuntimeError(f'PID {pid} 未退出，请核查')
    except FileNotFoundError:
        pass
    path.unlink(missing_ok=True)
    print(f'{name} 已停止')
PY
