"""Integer virtual time. Playback pacing is separate from event deadlines."""

from collections.abc import Callable
from enum import IntEnum

import simpy


class Stage(IntEnum):
    PHYSICAL = 0
    CALL = 1
    SERVICE = 2
    DISPATCH = 3


def milliseconds(value: int) -> int:
    if type(value) is not int or not 0 <= value <= 2**53 - 1:
        raise ValueError("Expected a nonnegative safe integer in milliseconds")
    return value


class Clock:
    def __init__(self):
        self._env = simpy.Environment()
        self._ready: list[tuple[Stage, Callable[[], None]]] = []
        self.paused = False

    @property
    def now(self) -> int:
        return int(self._env.now)

    @property
    def next_deadline(self) -> int | float:
        return self._env.peek()

    def schedule(self, delay: int, stage: Stage, action: Callable[[], None]) -> None:
        timeout = self._env.timeout(milliseconds(delay))
        timeout.callbacks.append(lambda _: self._ready.append((stage, action)))

    def advance(self, until_ms: int) -> None:
        if milliseconds(until_ms) < self.now:
            raise ValueError("Cannot reverse time")
        if self.paused:
            return
        # A marker also advances an empty queue. SimPy run(until=t) excludes t.
        self._env.timeout(until_ms - self.now)
        while self._env.peek() <= until_ms:
            instant = self._env.peek()
            while self._env.peek() == instant:
                self._env.step()
            # Stable sorting preserves insertion order within each stage.
            for _, action in sorted(self._ready, key=lambda item: item[0]):
                action()
            self._ready.clear()
