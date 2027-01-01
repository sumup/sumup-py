import logging
import re
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from threading import Lock

import httpx


@dataclass(frozen=True)
class DeprecationNotice:
    operation_id: str
    deprecated_at: datetime | None
    sunset_at: datetime | None
    successor_version: str | None
    documentation: str | None


DeprecationHandler = Callable[[DeprecationNotice], None]


def log_deprecation(notice: DeprecationNotice) -> None:
    logging.getLogger("sumup").warning("SumUp API deprecation: %s", notice)


class Deprecations:
    def __init__(self, handler: DeprecationHandler | None = log_deprecation) -> None:
        self._handler = handler
        self._last: dict[str, DeprecationNotice] = {}
        self._lock = Lock()

    def report(self, operation_id: str, headers: httpx.Headers) -> None:
        if self._handler is None:
            return

        deprecated_at = sunset_at = None
        if match := re.fullmatch(r"@(-?[0-9]{1,15})", headers.get("deprecation", "")):
            try:
                deprecated_at = datetime.fromtimestamp(int(match[1]), timezone.utc)
            except (ValueError, OverflowError, OSError):
                pass
        if sunset := headers.get("sunset"):
            try:
                sunset_at = parsedate_to_datetime(sunset)
            except (ValueError, OverflowError):
                pass
        if deprecated_at is None and sunset_at is None:
            return

        links = {
            rel: url
            for url, rel in re.findall(
                r'<([^<>\s]+)>\s*;\s*rel="(successor-version|deprecation)"',
                headers.get("link", ""),
            )
        }
        notice = DeprecationNotice(
            operation_id,
            deprecated_at,
            sunset_at,
            links.get("successor-version"),
            links.get("deprecation"),
        )
        with self._lock:
            if self._last.get(operation_id) == notice:
                return
            self._last[operation_id] = notice
        # Diagnostics must not interrupt payments or mask API errors.
        with suppress(Exception):
            self._handler(notice)
