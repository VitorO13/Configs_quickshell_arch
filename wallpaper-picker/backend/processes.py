"""Recover only engine groups carrying a controller-issued ownership token."""
import os
import signal
import time
import uuid
from pathlib import Path
from storage import STATE, read, write


def start_time(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[19]
    except (OSError, IndexError):
        return None


class OwnedProcesses:
    def __init__(self):
        self.token = uuid.uuid4().hex
        self.records = {}
        self.path = STATE / 'players.json'

    def environment(self):
        return {**os.environ, 'WALLPAPER_PICKER_OWNER': self.token}

    def remember(self, output, process):
        stamp = start_time(process.pid)
        if stamp is not None:
            self.records[output] = {'pid': process.pid, 'start': stamp, 'token': self.token}
            write(self.path, self.records)

    def forget(self, output, pid):
        if self.records.get(output, {}).get('pid') == pid:
            self.records.pop(output)
            write(self.path, self.records)

    @staticmethod
    def verified(record):
        if not isinstance(record, dict) or type(record.get('pid')) is not int or record['pid'] <= 1:
            return False
        pid = record['pid']
        token = record.get('token')
        if not isinstance(token, str) or not token or not isinstance(record.get('start'), str):
            return False
        def owned_process(candidate):
            return (candidate.stat().st_uid == os.getuid()
                    and os.getpgid(int(candidate.name)) == pid
                    and ('WALLPAPER_PICKER_OWNER=' + token).encode() in (candidate / 'environ').read_bytes().split(b'\0'))
        try:
            root = Path(f'/proc/{pid}')
            stamp = start_time(pid)
            if stamp is not None and stamp != record['start']:
                return False  # PID reuse; never signal the new process.
            if stamp is not None and owned_process(root):
                return True
            # A renderer can die before its CEF helper. Verify an inherited token
            # in the same session group before recovering such an orphan group.
            for candidate in Path('/proc').iterdir():
                if candidate.name.isdigit():
                    try:
                        if owned_process(candidate):
                            return True
                    except (OSError, ValueError):
                        continue
            return False
        except (OSError, ValueError):
            return False

    def recover(self):
        # Called only after the service has acquired its exclusive flock.
        saved = read(self.path, {})
        if not isinstance(saved, dict):
            saved = {}
        for record in saved.values():
            if not self.verified(record):
                continue
            pid = record['pid']
            try:
                os.killpg(pid, signal.SIGTERM)
                for _ in range(40):
                    if not self.verified(record):
                        break
                    time.sleep(.05)
                if self.verified(record):
                    os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.records = {}
        if saved:
            write(self.path, self.records)
