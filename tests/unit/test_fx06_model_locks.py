"""FX-6: a model lock left by a process that is gone is cleared; a wait on a live one says what it waits for."""

import os
import subprocess
import sys
import threading
import time

import pytest

from repoforge.synth import model as M


def _dead_pid():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def test_a_lock_whose_process_is_gone_is_taken_over(tmp_path, capsys):
    lock = tmp_path / "x-model.lock"
    lock.write_text(str(_dead_pid()), encoding="utf-8")
    t0 = time.monotonic()
    with M._Lock(lock, wait_s=5):
        assert lock.read_text(encoding="utf-8") == str(os.getpid())
    assert time.monotonic() - t0 < 3 and not lock.exists()
    assert "cleared" in capsys.readouterr().err


def test_a_wait_on_a_live_lock_reports_every_interval(tmp_path, capsys, monkeypatch):
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        lock = tmp_path / "x-model.lock"
        lock.write_text(str(holder.pid), encoding="utf-8")
        monkeypatch.setattr(M, "LOCK_REPORT_S", 0.5)
        with pytest.raises(M.ModelUnavailable):
            M._Lock(lock, wait_s=2.2).__enter__()
        lines = [ln for ln in capsys.readouterr().err.splitlines() if "waiting for model lock" in ln]
        assert len(lines) >= 2 and str(holder.pid) in lines[0] and "x-model.lock" in lines[0]
        assert lock.read_text(encoding="utf-8") == str(holder.pid)  # a live holder is never evicted
        assert holder.poll() is None  # and asking whether it is alive did not harm it
    finally:
        holder.kill()


def test_report_interval_is_thirty_seconds():
    assert M.LOCK_REPORT_S == 30.0


def test_a_released_lock_is_taken_by_the_waiter(tmp_path):
    lock = tmp_path / "x-model.lock"
    first = M._Lock(lock)
    first.__enter__()
    threading.Timer(0.5, first.__exit__).start()
    with M._Lock(lock, wait_s=10):
        pass
