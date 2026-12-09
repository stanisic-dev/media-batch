"""A cancel flag that every stage of a batch can check."""

from __future__ import annotations

import threading


class Cancelled(Exception):
    """Raised inside a worker when the batch was cancelled mid-file."""


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise Cancelled

    def wait(self, timeout: float) -> bool:
        return self._event.wait(timeout)
