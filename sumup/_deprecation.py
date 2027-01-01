import logging
import re
from contextlib import suppress
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx


def log_deprecation(logger: logging.Logger, headers: httpx.Headers) -> None:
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
    details = {
        "deprecated_at": deprecated_at.isoformat() if deprecated_at else None,
        "sunset_at": sunset_at.isoformat() if sunset_at else None,
        "successor_version": links.get("successor-version"),
        "documentation": links.get("deprecation"),
    }
    message = "SumUp API deprecation notice."
    if deprecated_at:
        message += f" Deprecated as of {details['deprecated_at']}."
    if sunset_at:
        message += f" Scheduled for removal on {details['sunset_at']}."
    if successor := details["successor_version"]:
        message += f" Use {successor} instead."
    if documentation := details["documentation"]:
        message += f" See {documentation}"

    # Diagnostics must not interrupt payments or mask API errors.
    with suppress(Exception):
        logger.warning(message, extra=details)
