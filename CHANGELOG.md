# Changelog

## 1.1.0 — 2026-12-01

### Added

- **TPAP fallback.** Firmware such as HS200 1.4.0 removes the KLAP and AES
  logins and only accepts TPAP, which leaves the device unavailable in Home
  Assistant. When a plain-http `SMART.*` device fails its normal login and
  confirms it knows the TPAP login, that connection is moved to a TPAP
  transport. Handles both variants of the firmware: the one that answers the
  KLAP handshake with a `200 OK` web page, and the one that advertises AES and
  refuses the handshake with error 1003.
- `username` and `password` options, for the TP-Link account the TPAP login
  needs. The password is kept in memory only and is not written into the
  devices' config entries.
- A 6-hour back-off for a device that refuses the configured account, since
  repeated refusals lock the device.
- A one-time log warning naming a device that looks like it moved to TPAP when
  no account is configured.

### Changed

- New requirement: `ecdsa>=0.19.1`, installed by Home Assistant on first start.
- The startup log line now also reports whether the TPAP fallback is on.
- README reworked to cover the TPAP case, its setup and its security notes.

### Notes

- The TPAP code in `custom_components/kasa_klap_fix/tpap/` is copied from the
  unmerged python-kasa pull request #1592 and is GPL-3.0-or-later.
- Tested against HS200(US) hardware 5.26 on firmware 1.4.0 with python-kasa
  0.10.2. Other models are untested.
- Existing setups need no changes; without `username` and `password` the
  component behaves as 1.0.1 did.

## 1.0.1 — 2026-09-29

### Changed

- python-kasa imports are deferred to an executor, which clears Home
  Assistant's "Detected blocking call to listdir" warning at startup.

## 1.0.0 — 2026-09-22

### Added

- Initial release: KLAP v1 → v2 retry and the unauthenticated XOR fallback for
  devices that answer port 9999, plus the optional `force_xor_hosts` setting.
- `hacs.json`, so the repository can be added to HACS as a custom repository.
