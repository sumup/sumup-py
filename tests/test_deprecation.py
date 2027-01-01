import asyncio
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from sumup import AsyncSumup, DeprecationNotice, Sumup

HEADERS = {
    "Deprecation": "@1798761600",
    "Link": '</next>; rel="next", </v2>; rel="successor-version", </guide>; rel="deprecation"',
}
SUNSET = "Thu, 01 Jul 2027 00:00:00 GMT"


def test_notice_per_operation_until_schedule_changes():
    notices = []

    def handler(notice: DeprecationNotice):
        notices.append(notice)
        raise RuntimeError("logger unavailable")

    with Sumup(deprecation_handler=handler) as sdk, patch.object(sdk._client, "get") as get:
        get.return_value = httpx.Response(200, json=[], headers=HEADERS)
        sdk.checkouts.list(checkout_reference="first")
        sdk.checkouts.list(checkout_reference="second")
        assert notices == [
            DeprecationNotice(
                "ListCheckouts", datetime(2027, 1, 1, tzinfo=timezone.utc), None, "/v2", "/guide"
            )
        ]
        get.return_value.headers["Sunset"] = SUNSET
        sdk.checkouts.list()
        assert len(notices) == 2
        assert notices[1].sunset_at == datetime(2027, 7, 1, tzinfo=timezone.utc)


def test_async_default_and_disabled(caplog):
    async def run():
        async with AsyncSumup() as sdk, AsyncSumup(deprecation_handler=None) as quiet:
            with patch.object(httpx.AsyncClient, "get") as get:
                get.return_value = httpx.Response(200, json=[], headers={"Deprecation": "invalid"})
                await sdk.checkouts.list()
                assert not caplog.records
                get.return_value.headers["Sunset"] = SUNSET
                await sdk.checkouts.list()
                await quiet.checkouts.list()

    asyncio.run(run())
    assert len(caplog.records) == 1
    assert "ListCheckouts" in caplog.text
