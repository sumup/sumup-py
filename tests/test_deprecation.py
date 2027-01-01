import asyncio
import logging
from unittest.mock import patch

import httpx

from sumup import AsyncSumup, Sumup

HEADERS = {
    "Deprecation": "@1798761600",
    "Link": '</next>; rel="next", </v2>; rel="successor-version", </guide>; rel="deprecation"',
}
SUNSET = "Thu, 01 Jul 2027 00:00:00 GMT"


def test_logs_every_response_with_deprecation_headers(caplog):
    logger = logging.getLogger("test.sumup")
    with Sumup(logger=logger) as sdk, patch.object(httpx.HTTPTransport, "handle_request") as send:
        send.side_effect = lambda _: httpx.Response(200, json=[], headers=HEADERS)
        sdk.checkouts.list(checkout_reference="first")
        sdk.checkouts.list(checkout_reference="second")
        assert len(caplog.records) == 2
        record = caplog.records[0]
        assert record.levelno == logging.WARNING
        assert record.name == logger.name
        assert record.message == (
            "SumUp API deprecation notice. Deprecated as of 2027-01-01T00:00:00+00:00."
            " Use /v2 instead. See /guide"
        )
        assert "first" not in record.message
        assert record.deprecated_at == "2027-01-01T00:00:00+00:00"
        assert record.successor_version == "/v2"
        assert record.documentation == "/guide"
        with patch.object(logger, "warning", side_effect=RuntimeError("unavailable")):
            assert sdk.checkouts.list() == []


def test_async_logging_is_opt_in(caplog):
    async def run():
        async with AsyncSumup(logger=logging.getLogger("test.sumup")) as sdk, AsyncSumup() as quiet:
            headers = {"Deprecation": "invalid"}
            with patch.object(httpx.AsyncHTTPTransport, "handle_async_request") as send:
                send.side_effect = lambda _: httpx.Response(200, json=[], headers=headers)
                await sdk.checkouts.list()
                headers["Sunset"] = SUNSET
                await quiet.checkouts.list()
                assert not caplog.records
                await sdk.checkouts.list()

    asyncio.run(run())
    assert len(caplog.records) == 1
    assert caplog.records[0].message == (
        "SumUp API deprecation notice. Scheduled for removal on 2027-07-01T00:00:00+00:00."
    )
    assert caplog.records[0].sunset_at == "2027-07-01T00:00:00+00:00"
