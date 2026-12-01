# SPDX-License-Identifier: MIT
# Copyright (c) 2026 IronAI Studio

"""Transport-free verification of a single, addressed configuration write."""

from dataclasses import dataclass
from enum import Enum, auto
from math import isfinite
from typing import Callable


class State(Enum):
    WAIT_BASELINE = auto()
    READY = auto()
    WAIT_RECEIPT = auto()
    WAIT_READBACK = auto()
    APPLIED = auto()
    WAIT_POST_BOOT = auto()
    ALREADY_SET = auto()
    DURABLE = auto()
    INVALID = auto()
    REJECTED = auto()
    NOT_RETAINED = auto()
    TIMEOUT = auto()
    INDETERMINATE = auto()


class Source(Enum):
    CONTROLLER_BASE = auto()
    REPORTED_ACTIVE = auto()
    GATEWAY_CACHE = auto()


@dataclass(frozen=True)
class Target:
    controller: int
    family: str
    zone: int
    slot: int = 0


@dataclass(frozen=True)
class Sample:
    target: Target
    boot: int
    observed_at: float
    value: tuple
    source: Source


def valid_pair(value, lower, upper):
    """Use limits established for this controller and zone. Compare decoded °C."""
    return (isinstance(value, (tuple, list)) and len(value) == 2
            and all(type(word) is int and 0 <= word <= 0xFFFF for word in value)
            and all(lower <= word / 64 - 64 <= upper for word in value))


def valid_week(value, lower, upper):
    """Conservative profile for authored intervals, independent of wire CRC."""
    return (isinstance(value, (tuple, list)) and len(value) == 7
            and all(isinstance(day, (tuple, list)) and len(day) == 5 for day in value)
            and all(interval is None or (
                isinstance(interval, (tuple, list)) and len(interval) == 3
                and all(type(word) is int for word in interval)
                and 0 <= interval[0] < interval[1] <= 1440
                and lower <= interval[2] / 64 - 64 <= upper and 0 <= interval[2] <= 0xFFFF
            ) for day in value for interval in day))


def immutable(value):
    if isinstance(value, (tuple, list)):
        return tuple(immutable(part) for part in value)
    return value


@dataclass
class WriteTransaction:
    target: Target
    requested: tuple
    boot: int
    opened_at: float
    timeout: float
    validate: Callable[[tuple], bool]
    state: State = State.WAIT_BASELINE
    baseline: tuple | None = None
    receipt_seen: bool = False
    reason: str = ""

    def __post_init__(self):
        if not isfinite(self.opened_at) or not isfinite(self.timeout) or self.timeout <= 0:
            raise ValueError("invalid transaction clock or timeout")
        self._now = self._fresh_after = self.opened_at
        self._deadline = self.opened_at + self.timeout
        self._token = None
        self._last_mismatch = None
        self.requested = immutable(self.requested)
        if not self.validate(self.requested):
            self._finish(State.INVALID, "value outside verified controller profile")

    def _finish(self, state, reason=""):
        self.state, self.reason = state, reason

    def _enter(self, state):
        self._finish(state)
        self._fresh_after = self._now
        self._deadline = self._now + self.timeout

    def advance(self, now):
        if not isfinite(now) or now < self._now:
            raise ValueError("transaction clock must be finite and monotonic")
        self._now = now
        if now >= self._deadline:
            if self.state in (State.WAIT_BASELINE, State.READY):
                self._finish(State.TIMEOUT, "command was never sent")
            elif self.state in (State.WAIT_RECEIPT, State.WAIT_READBACK):
                if self.receipt_seen and self._last_mismatch is not None:
                    self._finish(State.INDETERMINATE, "controller reported a different value")
                else:
                    self._finish(State.TIMEOUT, "write outcome remains unknown")
            elif self.state == State.WAIT_POST_BOOT:
                self._finish(State.TIMEOUT, "durability remains unverified")
        return self.state

    def observe(self, sample, now):
        self.advance(now)
        if (sample.target != self.target or sample.boot != self.boot
                or sample.source != Source.CONTROLLER_BASE
                or not self._fresh_after < sample.observed_at <= now):
            return self.state
        actual = immutable(sample.value)
        if self.state == State.WAIT_BASELINE:
            self.baseline = actual
            if actual == self.requested:
                self._finish(State.ALREADY_SET, "fresh controller baseline already matched")
            else:
                self._enter(State.READY)
        elif self.state in (State.WAIT_RECEIPT, State.WAIT_READBACK):
            if actual == self.requested:
                self._finish(State.APPLIED, "fresh controller base matched")
            else:
                self._last_mismatch = actual
        elif self.state == State.WAIT_POST_BOOT:
            if actual == self.requested:
                self._finish(State.DURABLE, "fresh controller base matched after restart")
            else:
                self._finish(State.NOT_RETAINED, "post-restart controller base differs")
        return self.state

    def sent(self, token, now):
        """Record a write emitted in an eligible WG slot. Token is a matcher key."""
        self.advance(now)
        if self.state != State.READY or token is None:
            return False
        self._token = token
        self._enter(State.WAIT_RECEIPT)
        return True

    def receipt(self, target, boot, token, now, *, explicitly_rejected=False):
        self.advance(now)
        if (self.state not in (State.WAIT_RECEIPT, State.WAIT_READBACK)
                or (target, boot, token) != (self.target, self.boot, self._token)):
            return self.state
        if explicitly_rejected:
            self._finish(State.REJECTED, "correlated explicit rejection")
        elif self.state == State.WAIT_RECEIPT:
            self.receipt_seen = True
            self.state = State.WAIT_READBACK
        return self.state

    def interrupted(self, now):
        self.advance(now)
        if self.state in (State.WAIT_RECEIPT, State.WAIT_READBACK, State.WAIT_POST_BOOT):
            self._finish(State.INDETERMINATE, "link lost during verification")
        elif self.state in (State.WAIT_BASELINE, State.READY):
            self._finish(State.INDETERMINATE, "baseline invalidated before sending")
        return self.state

    def controller_restarted(self, new_boot, now):
        self.advance(now)
        if new_boot <= self.boot:
            return self.state
        if self.state == State.APPLIED:
            self.boot = new_boot
            self._enter(State.WAIT_POST_BOOT)
        else:
            self.interrupted(now)
        return self.state
