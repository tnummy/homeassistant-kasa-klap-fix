# kasa_klap_fix

Makes Kasa devices work in Home Assistant when KLAP authentication fails with
"Device response did not match our challenge", despite correct credentials, or
when a firmware update (for example HS200 1.4.0) replaced KLAP with TPAP and the
device went unavailable.

## What it does

Patches python-kasa at runtime with three fallbacks, each used only after a
device's normal login fails:

1. **KLAP v1 -> v2 hashes.** Legacy IOT devices that took a firmware update keep
   the IOT command set but move to v2 hashing. python-kasa hard-codes
   `"IOT.KLAP": (IotProtocol, KlapTransport)` (v1), so they fail. Upstream
   PR #1731 only fixes devices reporting `lv >= 2`; devices signalling with
   `new_klap: 1` are missed because `EncryptionScheme` drops that field.

2. **Unauthenticated XOR.** If KLAP still fails and the device answers the
   legacy port 9999, that connection is switched to `XorTransport`, which needs
   no credentials at all.

3. **TPAP.** If a `SMART.*` device fails its KLAP or AES login and confirms it
   knows the TPAP login, that connection is switched to the TPAP transport in
   `tpap/`. Needs the TP-Link account; see "TPAP fallback" below.

It also asks every IOT-family device what type it is before creating it, so
strips, dimmers and wall switches reached this way are not created as a plain
plug.

Each decision is made per live connection, not from a list of IP addresses,
so it survives DHCP reassignment. Devices that authenticate normally are never
touched and take no extra round trip.

## Install

1. Copy this folder to `<config>/custom_components/kasa_klap_fix/`
2. Add to `configuration.yaml`:

       kasa_klap_fix:

3. Restart Home Assistant.

That is the whole configuration.

## Optional

`force_xor_hosts` skips the one doomed KLAP handshake per device at startup.
It is not required and is not recommended unless startup time matters:

    kasa_klap_fix:
      force_xor_hosts:
        - 192.168.1.50

## Security note

XOR is unauthenticated and unencrypted. Anyone on your LAN can control a device
reached this way. Port 9999 is already open on those devices regardless of
whether this integration uses it, so this adds no new exposure - but it is a
real property of the workaround.

## Verifying

After restart, check Settings > System > Logs for lines like:

    KLAP authentication failed for 192.168.1.50 but port 9999 is open;
    falling back to the unauthenticated XOR transport.

That means it worked.

## TPAP fallback (v1.1.0)

HS200 firmware 1.4.0 (and other `SMART.*` Kasa/Tapo firmware) replaces KLAP and
AES with TPAP, which no released python-kasa speaks. Home Assistant then shows
the device as unavailable while its entry still says "loaded", and the log has
`responded with unexpected klap response b'<html>...200 OK...'`.

With the TP-Link account configured, this component logs in to those devices
with TPAP instead:

    kasa_klap_fix:
      username: !secret tplink_username
      password: !secret tplink_password

- Decided per connection, like the XOR fallback: a device is only moved to TPAP
  after its normal login fails and it confirms it knows the TPAP login. Devices
  that still log in normally are not touched.
- The password is needed because TPAP proves knowledge of the real account
  password; the hash Home Assistant stores is not enough. It is used in memory
  only and is not written into the device's config entry.
- If a device refuses the account, it is left alone for 6 hours, because
  repeated refusals lock the device.
- `secrets.yaml` is a plaintext file on the Home Assistant host and is included
  in backups.
- The TPAP code in `tpap/` is copied from the unmerged python-kasa pull request
  #1592 and is GPL-3.0-or-later; the rest of the component is MIT. Remove this
  fallback once Home Assistant ships a python-kasa with TPAP support.
- Tested against HS200(US) hardware 5.26 on firmware 1.4.0 with python-kasa
  0.10.2. Other models are untested.
