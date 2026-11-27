"""Generate the page once, and keep it current with a watch loop."""

from __future__ import annotations

import atexit
import os
import signal
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional, Tuple

from .model import Spec
from .parse import parse_spec
from .render import render_page, render_stamp


def generate(spec_path: Path, out_path: Path) -> Tuple[bool, Spec]:
    """Write the page and its stamp for `spec_path`. Returns (page changed, parsed spec).

    The stamp is written after the page, so an open page that sees a new
    stamp always reloads into the new page.
    """
    text = spec_path.read_text(encoding="utf-8")
    spec = parse_spec(text, f"{spec_path.parent.name}/{spec_path.name}")
    page = render_page(spec)
    changed = write_if_changed(out_path, page)
    write_if_changed(stamp_file_for(out_path), render_stamp(page))
    return changed, spec


def stamp_file_for(out_path: Path) -> Path:
    """The small script an open page polls to learn the spec changed (see dashboard.js)."""
    return out_path.with_name(out_path.name + ".stamp.js")


def write_if_changed(path: Path, content: str) -> bool:
    """Atomically replace `path`, so a browser never reads a half-written page."""
    data = content.encode("utf-8")
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return True


def pid_file_for(out_path: Path) -> Path:
    return out_path.with_name(out_path.name + ".watch.pid")


def running_watcher(out_path: Path) -> Optional[int]:
    """PID of a live watcher already writing `out_path`, if there is one."""
    pid_file = pid_file_for(out_path)
    try:
        pid = int(pid_file.read_text().strip())
        os.kill(pid, 0)
    except (OSError, ValueError):
        return None
    return pid


def _claim_pid_file(out_path: Path) -> None:
    pid_file = pid_file_for(out_path)
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    pid_file.write_text(f"{os.getpid()}\n")

    def release() -> None:
        try:
            if pid_file.read_text().strip() == str(os.getpid()):
                pid_file.unlink()
        except OSError:
            pass

    atexit.register(release)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(0))


def _fingerprint(path: Path) -> Optional[Tuple[int, int]]:
    try:
        stat = path.stat()
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size


def watch(spec_path: Path, out_path: Path, interval: float, give_up_after: float) -> int:
    """Regenerate on every change to the spec until it has been gone `give_up_after` seconds.

    One watcher per output: a second one exits at once, so re-running the
    Specify stage never stacks watchers.
    """
    existing = running_watcher(out_path)
    if existing:
        print(f"dev3-spec-dashboard: already watching for {out_path} (pid {existing})", file=sys.stderr)
        return 0
    _claim_pid_file(out_path)
    last_seen = None
    missing_since = None
    while True:
        fingerprint = _fingerprint(spec_path)
        if fingerprint is None:
            missing_since = missing_since or time.monotonic()
            if time.monotonic() - missing_since > give_up_after:
                print(f"dev3-spec-dashboard: {spec_path} is gone; stopping", file=sys.stderr)
                return 0
        elif fingerprint != last_seen:
            missing_since = None
            last_seen = fingerprint
            try:
                if generate(spec_path, out_path)[0]:
                    print(f"dev3-spec-dashboard: updated {out_path}", file=sys.stderr, flush=True)
            except Exception as error:  # keep watching: the next save may fix it
                print(f"dev3-spec-dashboard: could not render {spec_path}: {error}", file=sys.stderr, flush=True)
        time.sleep(interval)
