"""The saved count for one SHRINCS key.

The count is the number of the next unused one-time key. `CounterStore.take()`
hands out a number only after the next number has been written and flushed
("store-then-sign", from the authors' state guide), so a crash between saving
and signing wastes one key instead of repeating one.

Limits, stated plainly:

- An ordinary file can be copied or restored from a backup, and it then looks
  perfectly healthy with an old number in it. The store cannot notice. That
  gap is the subject of the experiments.
- The flush is best effort. The file contents are forced to disk, and on
  systems that allow it the folder entry is too, but a plain filesystem gives
  no guarantee against a power cut undoing the last write. The authors' guide
  says a plain filesystem must not be the only store for real funds.
- Every failure here is answered the same way: refuse the small signature.
"""

import json
import os
from pathlib import Path
from typing import Optional


class StateUnavailable(Exception):
    """The count is missing, unreadable, for another key, locked or used up.
    The caller must not sign statefully."""


class CounterStore:
    def __init__(self, path: Path, pubkey: bytes, leaf_count: int):
        self.path = Path(path)
        self.pubkey = pubkey
        self.leaf_count = leaf_count

    def create(self) -> None:
        """Start a new count at zero, once. A marker file records that this
        key's count was created, so a count that later goes missing can never
        be started again from zero."""
        marker = Path(self._marker_path())
        if self.path.exists() or marker.exists():
            raise FileExistsError(f"a count was already created for {self.path.name}")
        marker.write_text(self.pubkey.hex(), encoding="utf-8")
        self._write(0)

    def peek(self) -> int:
        """Read the next unused number without taking it."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data["pubkey"] != self.pubkey.hex():
                raise StateUnavailable("count file belongs to a different key")
            nxt = data["next"]
            if type(nxt) is not int or nxt < 0:   # `type is`, since True is an int in Python
                raise StateUnavailable("count file holds an invalid number")
            return nxt
        except StateUnavailable:
            raise
        except (OSError, ValueError, KeyError, TypeError) as e:
            # The message leaves out the file path so logs stay free of local details.
            raise StateUnavailable(f"count file missing or unreadable ({type(e).__name__})") from e

    def take(self) -> int:
        """Reserve the next one-time key and return its number."""
        lock = self._lock()
        try:
            n = self.peek()
            if n >= self.leaf_count:
                raise StateUnavailable("all one-time keys are used")
            try:
                self._write(n + 1)
            except OSError as e:
                raise StateUnavailable(f"could not save the count ({type(e).__name__})") from e
            return n
        finally:
            os.close(lock)
            os.unlink(self._lock_path())

    def remaining(self) -> Optional[int]:
        try:
            return max(self.leaf_count - self.peek(), 0)
        except StateUnavailable:
            return None

    def lock_is_held(self) -> bool:
        return os.path.exists(self._lock_path())

    def break_lock(self) -> None:
        """Remove a lock left behind by a crash. Only the owner should call
        this, after making sure no other signer is running: a leftover lock
        keeps the wallet on the stateless path until it is cleared."""
        try:
            os.unlink(self._lock_path())
        except FileNotFoundError:
            pass

    def _lock_path(self) -> str:
        return str(self.path) + ".lock"

    def _marker_path(self) -> str:
        return str(self.path) + ".created"

    def _lock(self) -> int:
        # O_EXCL makes creation fail if another signer holds the lock.
        try:
            return os.open(self._lock_path(), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as e:
            raise StateUnavailable("another signer holds the lock, or a crash left one behind") from e

    def _write(self, nxt: int) -> None:
        """Write to a temporary file, force it to disk, then swap it in, so the
        count file is always either the old version or the new one."""
        tmp = Path(str(self.path) + ".tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"pubkey": self.pubkey.hex(), "next": nxt}, fh)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except OSError:
            tmp.unlink(missing_ok=True)
            raise
        self._sync_folder()

    def _sync_folder(self) -> None:
        """Force the rename itself to disk where the system allows opening a
        folder (POSIX). Windows does not, so this is skipped there."""
        try:
            fd = os.open(self.path.parent, os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(fd)
        except OSError:
            pass
        finally:
            os.close(fd)
