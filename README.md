# homeassistant-kasa-klap-fix

A Home Assistant custom component that works around local login failures on
Kasa devices after firmware updates:

- KLAP authentication errors — `Device response did not match our challenge` /
  `Credentials must be supplied` — despite correct TP-Link credentials.
- Devices that went **unavailable after a firmware update to TPAP** (for
  example HS200 firmware 1.4.0), with
  `responded with unexpected klap response b'<html>...200 OK...'` in the log.

If some of your Kasa switches/plugs work fine in Home Assistant but a handful
refuse no matter what you type, or dropped out overnight after an automatic
firmware update, this is for you.

![Quick-start infographic for v1.1.2 and newer: install the component through HACS or by copying it to custom_components, add kasa_klap_fix with your TP-Link account to configuration.yaml, put the login in secrets.yaml, check the configuration and restart, and your devices reconnect](docs/infographic.png)

If you're using v1.0.0 or v1.0.1, follow [these instructions](docs/infographic-v1.0.jpg)
instead.

## The problem

Newer Kasa firmware breaks local authentication in a few different ways:

1. **Wrong KLAP hash version.** Legacy IOT-family devices that take a firmware
   update keep the old command set but switch to KLAP **v2** hashing.
   python-kasa hard-codes `"IOT.KLAP": (IotProtocol, KlapTransport)` (v1), so
   they fail. Upstream [PR #1731](https://github.com/python-kasa/python-kasa/pull/1731)
   fixes this only for devices reporting `login_version >= 2`; devices that
   signal with `new_klap: 1` are missed, because `EncryptionScheme` has no
   `new_klap` field and drops it during parsing
   ([#1740](https://github.com/python-kasa/python-kasa/issues/1740)).

2. **A credential the account password can't reproduce.** The newest factory
   firmware on some devices validates against a per-device secret provisioned by
   the cloud, not a hash of your username/password. No derivation of your
   credentials authenticates them
   ([#1752](https://github.com/python-kasa/python-kasa/issues/1752),
   [#1754](https://github.com/python-kasa/python-kasa/issues/1754),
   [home-assistant/core#160234](https://github.com/home-assistant/core/issues/160234)).
   Many of these same devices, however, still answer the **legacy XOR protocol**
   on port 9999, which needs no credentials at all.

3. **KLAP and AES replaced by TPAP.** Firmware such as HS200 1.4.0 removes the
   KLAP and AES logins and only accepts TPAP, a SPAKE2+ login that no released
   python-kasa speaks. The device stays on Wi-Fi and works in the Kasa app, but
   Home Assistant shows it as unavailable while its entry still says "loaded".
   Depending on the Kasa app's Third-Party Compatibility setting it answers the
   KLAP handshake with a plain `200 OK` web page, or advertises AES and refuses
   the AES handshake with error 1003. Port 9999 is closed, so the XOR fallback
   cannot help
   ([home-assistant/core#194200](https://github.com/home-assistant/core/issues/194200),
   [python-kasa#1590](https://github.com/python-kasa/python-kasa/issues/1590),
   [#1847](https://github.com/python-kasa/python-kasa/issues/1847)).

4. **Wrong device type after a KLAP reconnect.** Not a login failure, but it
   shows up on the same devices: python-kasa 0.10.x decides what an IOT-family
   device *is* from its family name when reconnecting over KLAP, and that name
   always means "plug". An HS300 strip then appears as a single plug with no
   outlets, and dimmers lose their brightness control
   ([#2](https://github.com/tnummy/homeassistant-kasa-klap-fix/issues/2)).

## What this does

Patches python-kasa at runtime with three fallbacks, each used only after a
device's normal login fails:

1. **KLAP v1 → v2.** Retries the handshake with v2 hashes before giving up.
2. **Unauthenticated XOR.** If KLAP still fails and the device answers port
   9999, switches that connection to `XorTransport` — no credentials needed.
3. **TPAP** (v1.1.0). If a `SMART.*` device fails its KLAP or AES login and
   confirms it knows the TPAP login, switches that connection to a TPAP
   transport. This one needs your TP-Link account password; see
   [TPAP setup](#tpap-setup).

It also asks every IOT-family device what type it is before creating it
(v1.1.1), so strips, dimmers and wall switches reached through these fallbacks
get their outlets, brightness and sensors instead of appearing as a plain plug.

Every decision is made per live connection, from how the device actually
answers, not from a list of IPs, so it survives DHCP reassignment. Devices that
authenticate normally are never touched and take no extra round trip, which
makes it safe on a mixed fleet.

## Install

1. Copy `custom_components/kasa_klap_fix/` into your Home Assistant
   `config/custom_components/` directory.
2. Add to `configuration.yaml`:

       kasa_klap_fix:

3. Restart Home Assistant.

That is the whole configuration for the KLAP and XOR fallbacks. After restart
you should see in the logs (Settings → System → Logs):

    kasa_klap_fix: patch applied (XOR forced for: no hosts)

and, when an affected device connects:

    KLAP authentication failed for <ip> but port 9999 is open;
    falling back to the unauthenticated XOR transport.

Installing through HACS works too: add this repository as a custom repository
of type Integration, download it, then do steps 2 and 3.

### TPAP setup

Devices whose firmware moved to TPAP also need your TP-Link account, because
TPAP proves knowledge of the real account password and the one-way hash Home
Assistant stores is not enough.

1. Add to `secrets.yaml`:

       tplink_username: "you@example.com"
       tplink_password: "your-password"

2. Change the entry in `configuration.yaml` to:

       kasa_klap_fix:
         username: !secret tplink_username
         password: !secret tplink_password

3. Restart Home Assistant. It installs one extra package (`ecdsa`) on first
   start.

When an affected device connects you should see:

    <ip> no longer accepts KlapTransportV2 (...); logged in with TPAP instead.

Without the account configured, the component logs a one-time warning naming
the device and leaves it as it is.

### Optional

`force_xor_hosts` skips the one doomed KLAP handshake per device at startup. Not
required — the automatic fallback handles it either way:

    kasa_klap_fix:
      force_xor_hosts:
        - 192.168.1.50

## Security notes

**XOR** is unauthenticated and unencrypted. Any device reached via the XOR
fallback can be controlled by anything on your LAN. Port 9999 is already open on
those devices regardless of whether this component uses it, so this adds no new
network exposure — but it is a real property of the workaround. If you segment
your network, keep these devices on a trusted VLAN.

**TPAP** needs your TP-Link account password in `secrets.yaml`, which is a
plaintext file on the Home Assistant host and is included in backups. The
component keeps the password in memory only: it is not written into the
devices' config entries (upstream's transport would store it there, base64
encoded; this copy does not).

A device counts every refused TPAP login toward a lockout. If a device refuses
the configured account, the component logs an error and does not try that
device again for 6 hours. Asking a device whether it knows TPAP is
unauthenticated and does not count toward the lockout.

## Status

This is a **workaround pending an upstream fix**, not a permanent solution. It
monkey-patches python-kasa at runtime; the imports are written to tolerate the
class-location changes python-kasa has made across releases, but a larger
internal refactor upstream could still require an update here. Track the real
fix at:

- python-kasa [#1740](https://github.com/python-kasa/python-kasa/issues/1740),
  [#1752](https://github.com/python-kasa/python-kasa/issues/1752),
  [#1754](https://github.com/python-kasa/python-kasa/issues/1754)
- [PR #1731](https://github.com/python-kasa/python-kasa/pull/1731)
- home-assistant/core [#160234](https://github.com/home-assistant/core/issues/160234)
- TPAP: python-kasa [#1590](https://github.com/python-kasa/python-kasa/issues/1590)
  and [PR #1592](https://github.com/python-kasa/python-kasa/pull/1592),
  home-assistant/core [#194200](https://github.com/home-assistant/core/issues/194200)

When the upstream fixes land, this component becomes a no-op (each fallback
only fires *after* a normal login failure) and can be removed.

The TPAP fallback has been tested against HS200(US) hardware 5.26 on firmware
1.4.0, with python-kasa 0.10.2. It is written for any plain-http `SMART.*`
device, but other models are untested.

## Changelog

- **1.1.2** (2026-12-01) — fixes devices failing at startup after 1.1.0 (the
  patch could be applied too late), and the TP-Link account being ignored for
  devices with no stored login. **Use this instead of 1.1.0 or 1.1.1.**
- **1.1.1** (2026-12-01) — strips, dimmers and wall switches no longer show up
  as a plain plug after a KLAP reconnect
  ([#2](https://github.com/tnummy/homeassistant-kasa-klap-fix/issues/2)).
- **1.1.0** (2026-12-01) — TPAP fallback for firmware that dropped KLAP and AES
  (for example HS200 1.4.0); new `username` / `password` options; new `ecdsa`
  requirement.
- **1.0.1** (2026-09-29) — python-kasa imports deferred to an executor, clearing
  Home Assistant's blocking-call warning at startup.
- **1.0.0** (2026-09-22) — initial release: KLAP v1 → v2 retry and the
  unauthenticated XOR fallback.

Full details are in [CHANGELOG.md](CHANGELOG.md).

## License

The component's own code (`__init__.py`, `patch.py`) is MIT — see
[LICENSE](LICENSE).

The TPAP code in `custom_components/kasa_klap_fix/tpap/` is copied, with small
changes marked in the files, from the unmerged python-kasa
[PR #1592](https://github.com/python-kasa/python-kasa/pull/1592) and is
**GPL-3.0-or-later**, like python-kasa itself. The component as distributed
with that folder is therefore covered by the GPL-3.0 terms.
