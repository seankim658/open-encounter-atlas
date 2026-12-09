from __future__ import annotations

import fcntl
import os
import threading
from pathlib import Path

import pytest

from atlas_runtime.errors import RuntimeSetupError
from atlas_runtime.lock import batch_lock


def lock_is_free(path: Path) -> bool:
    with path.open("rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        fcntl.flock(handle, fcntl.LOCK_UN)
        return True


def test_lock_is_held_for_the_whole_block_and_released_after(tmp_path: Path) -> None:
    path = tmp_path / "batch.lock"
    with batch_lock(path):
        assert not lock_is_free(path)
    assert lock_is_free(path)


def test_lock_is_released_when_the_block_raises(tmp_path: Path) -> None:
    path = tmp_path / "batch.lock"
    with pytest.raises(ValueError, match="stage failed"), batch_lock(path):
        raise ValueError("stage failed")
    assert lock_is_free(path)


def test_second_holder_waits_for_the_first(tmp_path: Path) -> None:
    path = tmp_path / "batch.lock"
    order: list[str] = []
    entered = threading.Event()

    def second() -> None:
        with batch_lock(path):
            order.append("second")
            entered.set()

    with batch_lock(path):
        waiter = threading.Thread(target=second)
        waiter.start()
        assert not entered.wait(timeout=0.3)
        order.append("first done")
    assert entered.wait(timeout=5)
    waiter.join(timeout=5)
    assert order == ["first done", "second"]


def test_missing_lock_file_is_created(tmp_path: Path) -> None:
    path = tmp_path / "batch.lock"
    with batch_lock(path):
        assert path.exists()
        assert not lock_is_free(path)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write any file, so this proves nothing")
def test_lock_file_the_job_cannot_write_still_locks(tmp_path: Path) -> None:
    path = tmp_path / "batch.lock"
    path.touch()
    path.chmod(0o444)
    with batch_lock(path):
        assert not lock_is_free(path)


def test_no_path_takes_no_lock(tmp_path: Path) -> None:
    with batch_lock(None):
        pass
    assert list(tmp_path.iterdir()) == []


def test_missing_folder_names_the_lock_file(tmp_path: Path) -> None:
    path = tmp_path / "absent" / "batch.lock"
    with (
        pytest.raises(RuntimeSetupError, match="cannot open the batch lock file"),
        batch_lock(path),
    ):
        pass
