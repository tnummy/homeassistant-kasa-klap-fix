"""Patch python-kasa so KLAP-failing Kasa devices work again.

Add to configuration.yaml:

    kasa_klap_fix:

For devices whose firmware moved to TPAP, also give the TP-Link account:

    kasa_klap_fix:
      username: !secret tplink_username
      password: !secret tplink_password
"""

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

_LOGGER = logging.getLogger(__name__)

DOMAIN = "kasa_klap_fix"
CONF_FORCE_XOR_HOSTS = "force_xor_hosts"
CONF_USERNAME = "username"
CONF_PASSWORD = "password"

_OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_FORCE_XOR_HOSTS, default=list): vol.All(
            cv.ensure_list, [cv.string]
        ),
        vol.Inclusive(CONF_USERNAME, "tplink_account"): cv.string,
        vol.Inclusive(CONF_PASSWORD, "tplink_account"): cv.string,
    }
)

# `kasa_klap_fix:` with nothing after it parses as None, not {}.
CONFIG_SCHEMA = vol.Schema(
    {DOMAIN: vol.Any(_OPTIONS_SCHEMA, None)},
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Apply the patch before the tplink integration connects."""
    domain_config = config.get(DOMAIN) or {}
    hosts = domain_config.get(CONF_FORCE_XOR_HOSTS) or []
    account = None
    if domain_config.get(CONF_USERNAME):
        account = (domain_config[CONF_USERNAME], domain_config[CONF_PASSWORD])
    try:
        # Imported here, not at module level, so an import problem is reported
        # in the log instead of silently preventing the integration from
        # loading. This import is cheap: patch.py defers the python-kasa
        # imports into apply(), which runs in the executor below.
        from .patch import apply, resolved_imports

        await hass.async_add_executor_job(apply, hosts, account)
        _LOGGER.debug("kasa_klap_fix: resolved %s", resolved_imports())
    except Exception:
        _LOGGER.exception("kasa_klap_fix: FAILED to apply patch")
        return False
    _LOGGER.info(
        "kasa_klap_fix: patch applied (XOR forced for: %s; TP-Link account for "
        "TPAP: %s)",
        ", ".join(hosts) if hosts else "no hosts",
        "configured" if account else "not configured",
    )

    # The TPAP transport's imports are slow, so they are kept out of apply()
    # and warmed up here in the background instead.
    from .patch import load_tpap

    hass.async_add_executor_job(load_tpap)

    async def _retry_failed_entries(_event: Event) -> None:
        """Give tplink entries that failed during startup one more try.

        Nothing orders this component before the tplink integration, so an
        entry can try its device before the patch is in place. A login
        failure then leaves it in an error state that Home Assistant does
        not retry by itself.
        """
        for entry in hass.config_entries.async_entries("tplink"):
            if entry.state is ConfigEntryState.SETUP_ERROR:
                _LOGGER.info(
                    "kasa_klap_fix: retrying %s, which failed during startup",
                    entry.title,
                )
                hass.config_entries.async_schedule_reload(entry.entry_id)

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _retry_failed_entries)
    return True
