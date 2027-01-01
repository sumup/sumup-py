import datetime
import platform
import sys
import typing
from collections.abc import Mapping, Sequence
from functools import lru_cache

import httpx

from ._api_version import __api_version__
from ._deprecation import Deprecations
from ._secret import Secret
from ._version import __version__

HeaderTypes = typing.Mapping[str, str]
PrimitiveQueryValue = str | int | float
QueryValue = PrimitiveQueryValue | typing.Sequence[PrimitiveQueryValue]
QueryParamTypes = typing.Mapping[str, QueryValue]


class NotGivenType:
    __slots__ = ()


NOT_GIVEN = NotGivenType()


class BaseResource:
    @staticmethod
    def version() -> str:
        return f"v{__version__}"


def serialize_request_data(value: object) -> object:
    if isinstance(value, Secret):
        return value.value()
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(key): serialize_request_data(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [serialize_request_data(item) for item in value]
    return value


def serialize_query_params(value: QueryParamTypes) -> QueryParamTypes:
    return typing.cast(QueryParamTypes, serialize_request_data(value))


def runtime_headers() -> dict[str, str]:
    return dict(_runtime_headers())


@lru_cache(maxsize=1)
def _runtime_headers() -> tuple[tuple[str, str], ...]:
    arch_raw = platform.machine()
    arch = arch_raw.lower() if arch_raw else ""
    arch_map = {
        "x86_64": "x86_64",
        "x64": "x86_64",
        "amd64": "x86_64",
        "x86": "x86",
        "i386": "x86",
        "i686": "x86",
        "ia32": "x86",
        "x32": "x86",
        "aarch64": "arm64",
        "arm64": "arm64",
        "arm": "arm",
    }
    arch = arch_map.get(arch, "unknown")

    os_name = sys.platform
    os_map = {
        "win32": "windows",
        "linux": "linux",
        "darwin": "darwin",
    }
    os_name = os_map.get(os_name, os_name)

    return (
        ("X-Sumup-Api-Version", __api_version__),
        ("X-Sumup-Lang", "python"),
        ("X-Sumup-Package-Version", __version__),
        ("X-Sumup-Os", os_name),
        ("X-Sumup-Arch", arch),
        ("X-Sumup-Runtime", "python"),
        ("X-Sumup-Runtime-Version", platform.python_version()),
    )


class Resource(BaseResource):
    _client: httpx.Client

    def __init__(self, client: httpx.Client, deprecations: Deprecations | None = None) -> None:
        self._client = client
        self._deprecations = deprecations or Deprecations()


class AsyncResource(BaseResource):
    _client: httpx.AsyncClient

    def __init__(self, client: httpx.AsyncClient, deprecations: Deprecations | None = None) -> None:
        self._client = client
        self._deprecations = deprecations or Deprecations()
