# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Opt-in, ordered routing for side-effect-free model inference."""

from __future__ import absolute_import

import re
from collections import namedtuple
from threading import Lock
from time import time

try:
    from time import monotonic
except ImportError:  # Python 2
    monotonic = time

try:
    STRING = basestring
except NameError:
    STRING = str

NAME = re.compile(r'\A[a-zA-Z0-9_-]{1,64}\Z')
MAX_CANDIDATES = 16
MAX_SECONDS = 3600
Result = namedtuple('Result', 'source value attempted')


class AIError(Exception):
    """Base for provider, validation and routing failures."""


class Rejected(AIError):
    """Permanent provider failure or refusal. The chain must stop."""


class Unavailable(AIError):
    """Adapters explicitly signal a transient, safe-to-fail-over error."""


class InvalidAnswer(AIError):
    """A validator may allow trying another model without pausing this one."""


class Truncated(InvalidAnswer):
    """The provider explicitly reported reaching its output token budget."""


class Exhausted(AIError):
    """No eligible backend succeeded. Never includes input or provider errors."""

    def __init__(self, attempted):
        self.attempted = tuple(attempted)
        Exception.__init__(self, 'no_available_model')


def _seconds(value, lower):
    if type(value) not in (int, float) or not lower <= value <= MAX_SECONDS:
        raise ValueError('invalid_seconds')
    return value


class Router(object):
    """Each instance owns an explicit model order and independent cooldowns.

    Provide callables accepting (payload, timeout_seconds). Adapters enforce
    their transport deadlines. Never put actions or delivery in the chain.
    """

    def __init__(self, adapters, order=(), timeout=15, pause=0, clock=monotonic):
        if not isinstance(order, (list, tuple)) or len(order) > MAX_CANDIDATES:
            raise ValueError('invalid_order')
        self._chain = []
        self._until = {}
        self._lock = Lock()
        self._timeout = _seconds(timeout, 0.001)
        self._pause = _seconds(pause, 0)
        self._clock = clock
        for name in order:
            if (not isinstance(name, STRING) or not NAME.match(name)
                    or name in self._until or not callable(adapters.get(name))):
                raise ValueError('invalid_candidate')
            self._chain.append((name, adapters[name]))
            self._until[name] = float('-inf')

    def run(self, payload, validate=None, budget=60):
        """Try eligible candidates once. Fail closed on all other exceptions."""
        deadline = self._clock() + _seconds(budget, 0.001)
        attempted = []
        for name, adapter in self._chain:
            now = self._clock()
            if now >= deadline:
                break
            with self._lock:
                if now < self._until[name]:
                    continue
            attempted.append(name)
            try:
                raw = adapter(payload, min(self._timeout, deadline - now))
            except Truncated:
                # A larger output budget on the next model may suffice.
                # This is independent of the current model's availability.
                continue
            except Unavailable:
                with self._lock:
                    self._until[name] = self._clock() + self._pause
                continue
            if self._clock() >= deadline:
                break
            try:
                value = validate(raw) if validate is not None else raw
            except InvalidAnswer:
                continue
            if self._clock() >= deadline:
                break
            return Result(name, value, tuple(attempted))
        raise Exhausted(attempted)
