import json
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / 'scripts/monitor/core'
sys.path.insert(0, str(CORE))
from supervisor import supervise
from monitor_poll import EXTRACT_JS
from playwright.sync_api import sync_playwright


class TestRecovery(unittest.TestCase):
    def test_full_page_extract_has_no_40_message_window(self):
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
            page = browser.new_page()
            page.set_content(''.join(f'<div class="pointList msglay">消息{i}</div>' for i in range(105)))
            data = json.loads(page.evaluate(EXTRACT_JS))
            browser.close()
        self.assertEqual(len(data['recent']), 105)
        self.assertEqual(data['recent'][0]['text'], '消息0')

    def test_crash_restarts_and_stop_does_not_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            attempts = root / 'attempts'
            code = "from pathlib import Path;import sys,time;p=Path(sys.argv[1]);n=int(p.read_text())+1 if p.exists() else 1;p.write_text(str(n));sys.exit(7) if n==1 else time.sleep(30)"
            stop = threading.Event()
            t = threading.Thread(target=supervise, args=([sys.executable, '-c', code, str(attempts)], root, datetime.now()+timedelta(seconds=10), 0.05, stop))
            t.start()
            try:
                until = time.monotonic()+5
                while time.monotonic()<until:
                    if attempts.exists() and attempts.read_text()=='2':break
                    time.sleep(.05)
                self.assertEqual(attempts.read_text(), '2')
                # 第二个守护必须立即返回，不能产生第三个子进程。
                supervise([sys.executable, '-c', code, str(attempts)], root, datetime.now()+timedelta(seconds=1))
                self.assertEqual(attempts.read_text(), '2')
            finally:
                stop.set();t.join(7)
            self.assertFalse(t.is_alive())
            self.assertEqual(attempts.read_text(), '2')
            self.assertIn('rc=7', (root/'logs/supervisor.log').read_text())
            self.assertFalse((root/'supervisor.pid').exists())

    def test_deadline_prevents_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'unexpected'
            supervise([sys.executable,'-c',f"open({str(marker)!r},'w').close()"],tmp,datetime.now()-timedelta(seconds=1))
            self.assertFalse(marker.exists())

    def test_deadline_stops_running_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            started=time.monotonic()
            supervise([sys.executable,'-c','import time;time.sleep(30)'],tmp,
                      datetime.now()+timedelta(seconds=.3))
            self.assertLess(time.monotonic()-started, 3)
            self.assertIn('stopped', (Path(tmp)/'logs/supervisor.log').read_text())

    def test_orphan_descendant_is_killed(self):
        import os, signal, subprocess
        from supervisor import terminate_group
        with tempfile.TemporaryDirectory() as tmp:
            marker=Path(tmp)/'pid'
            grandchild="import os,signal,time;from pathlib import Path;signal.signal(signal.SIGTERM,signal.SIG_IGN);Path("+repr(str(marker))+").write_text(str(os.getpid()));time.sleep(30)"
            parent="import subprocess,sys;subprocess.Popen([sys.executable,'-c',"+repr(grandchild)+"])"
            child=subprocess.Popen([sys.executable,'-c',parent],start_new_session=True)
            child.wait()
            try:
                until=time.monotonic()+3
                while not marker.exists() and time.monotonic()<until:time.sleep(.05)
                self.assertTrue(marker.exists())
                terminate_group(child,grace=.2)
                pid=int(marker.read_text())
                until=time.monotonic()+2
                while time.monotonic()<until:
                    stat=Path(f'/proc/{pid}/stat')
                    if not stat.exists() or stat.read_text().split()[2]=='Z':break
                    time.sleep(.05)
                self.assertTrue(not stat.exists() or stat.read_text().split()[2]=='Z')
            finally:
                try:os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError:pass

    def test_login_releases_browser_and_keeps_child_in_worker_group(self):
        from unittest.mock import Mock, patch
        import monitor_poll
        events=[]
        context=Mock();context.close.side_effect=lambda:events.append('close')
        child=Mock();child.wait.side_effect=lambda **kw:events.append('login')
        def launch(*args,**kwargs):
            self.assertEqual(events,['close']);self.assertNotIn('start_new_session',kwargs);return child
        def reopen():events.append('reopen');return 'context','page'
        with tempfile.TemporaryDirectory() as tmp, patch.object(monitor_poll,'TMP',Path(tmp)), patch('subprocess.Popen',side_effect=launch):
            self.assertEqual(monitor_poll.login_and_reopen(context,reopen),('context','page'))
        self.assertEqual(events,['close','login','reopen'])

    def test_uncertain_batch_is_preserved_without_replay(self):
        from unittest.mock import patch
        import monitor_poll
        with tempfile.TemporaryDirectory() as tmp, patch.object(monitor_poll,'RUNTIME',Path(tmp)):
            p=Path(tmp)/'editor_inflight.json';p.write_text('{"messages": ["未确认"]}')
            monitor_poll.preserve_inflight()
            self.assertFalse(p.exists())
            files=list((Path(tmp)/'recovery').glob('*/*.json'))
            self.assertEqual(len(files),1)
            self.assertEqual(json.loads(files[0].read_text())['messages'],['未确认'])

    def test_history_failure_closes_tab(self):
        from unittest.mock import Mock
        from monitor_poll import read_history
        ctx=Mock();page=ctx.new_page.return_value
        page.wait_for_selector.side_effect=TimeoutError('未载入历史')
        with self.assertRaises(TimeoutError):read_history(ctx)
        page.close.assert_called_once()

    def test_login_timeout_exits_worker_for_supervisor_cleanup(self):
        import subprocess
        from unittest.mock import Mock, patch
        import monitor_poll
        child=Mock();child.wait.side_effect=subprocess.TimeoutExpired('login',900)
        ctx=Mock();reopen=Mock()
        with tempfile.TemporaryDirectory() as tmp, patch.object(monitor_poll,'TMP',Path(tmp)), patch('subprocess.Popen',return_value=child):
            with self.assertRaises(SystemExit):monitor_poll.login_and_reopen(ctx,reopen)
            reopen.assert_not_called()
