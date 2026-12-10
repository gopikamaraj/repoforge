"""The Docker wait reads free RAM on Linux too (the demo VM has no PowerShell; every page-made build failed there)."""

from __future__ import annotations

from repoforge.irloop import stages


def test_meminfo_available_is_read_in_gb(tmp_path):
    f = tmp_path / "meminfo"
    f.write_text("MemTotal:       16000000 kB\nMemFree:         1000000 kB\nMemAvailable:   11534336 kB\n", encoding="ascii")
    assert stages._meminfo_available_gb(f) == 11.0  # noqa: SLF001


def test_linux_never_calls_powershell(monkeypatch, tmp_path):
    f = tmp_path / "meminfo"
    f.write_text("MemAvailable:   2097152 kB\n", encoding="ascii")
    monkeypatch.setattr(stages.sys, "platform", "linux")
    monkeypatch.setattr(stages, "Path", lambda p: f if p == "/proc/meminfo" else stages.Path(p))
    monkeypatch.setattr(stages.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("subprocess")))
    assert stages.free_gb() == 2.0
