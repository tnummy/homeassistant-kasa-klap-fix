"""Login parameters and SSL context for the vendored TPAP transport.

In python-kasa pull request #1592 these live in kasa/deviceconfig.py and
kasa/transports/sslcontext.py. Released python-kasa has neither, so they are
kept here (GPL-3.0-or-later, same source as transport.py).
"""

from __future__ import annotations

import asyncio
import ssl
from dataclasses import dataclass
from functools import cache
from typing import Any


@dataclass(kw_only=True)
class TpapParameters:
    """TPAP login parameters, as the device announces them."""

    #: 0 for http, 1 for TLS without verification, 2 for verified TLS
    tls: int = 0
    #: Port of the TPAP endpoint, the transport default if not set
    port: int | None = None
    #: Passcode types the device accepts, 2 is the account password
    pake: list[int] | None = None
    #: Whether the device proves itself with its attestation certificate
    dac: bool = False
    #: Camera user name hash: 0 for MD5, 1 for SHA-256
    user_hash_type: int | None = None
    #: Device MAC, which the default passcode is derived from
    mac: str | None = None
    #: md5 of the user name of the TP-Link account that owns the device
    owner: str | None = None

    @classmethod
    def _from_tpap_object(
        cls,
        tpap: dict[str, Any],
        *,
        mac: str | None = None,
        owner: str | None = None,
    ) -> TpapParameters:
        """Return the login a ``tpap`` object from the device announces."""

        def as_int(value: Any) -> int | None:
            if isinstance(value, bool):
                return None
            if isinstance(value, int):
                return value
            if isinstance(value, str):
                try:
                    return int(value.strip())
                except ValueError:
                    return None
            return None

        pake = tpap.get("pake")
        passcode_types = None
        if isinstance(pake, list):
            parsed_types = [value for value in map(as_int, pake) if value is not None]
            # An explicitly empty list has family-specific meaning. An invalid
            # list must not become an instruction to try a default passcode.
            if not pake or parsed_types:
                passcode_types = parsed_types
        return cls(
            tls=as_int(tpap.get("tls")) or 0,
            port=as_int(tpap.get("port")),
            pake=passcode_types,
            dac=as_int(tpap.get("dac")) == 1,
            user_hash_type=as_int(tpap.get("user_hash_type")),
            mac=mac,
            owner=owner,
        )


LEGACY_CIPHERS = [
    "AES256-GCM-SHA384",
    "AES256-SHA256",
    "AES128-GCM-SHA256",
    "AES128-SHA256",
    "AES256-SHA",
    "AES128-SHA",
    "ECDHE-RSA-AES128-SHA",
    "ECDHE-RSA-AES256-SHA",
    "ECDHE-ECDSA-AES128-SHA",
    "ECDHE-ECDSA-AES256-SHA",
]


@cache
def _create_ssl_context() -> ssl.SSLContext:
    """Return the cached unverified context, blocking on first use."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    default = [cipher["name"] for cipher in context.get_ciphers()]
    context.set_ciphers(":".join([*default, *LEGACY_CIPHERS]))
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


async def get_ssl_context() -> ssl.SSLContext:
    """Return the cached context, created in an executor as that blocks."""
    return await asyncio.get_running_loop().run_in_executor(None, _create_ssl_context)
