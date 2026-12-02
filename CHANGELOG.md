# Changelog

## 1.1.2 — 2026-12-01

### Fixed

- **Devices failing at startup that worked before 1.1.0.** Importing the TPAP
  code made this component slower to start than the tplink integration, so
  devices could try to log in before the patch was applied. Those that depend
  on the KLAP v2 or XOR fallback then failed with "could not authenticate" and
  stayed that way until reloaded. The TPAP code is now imported in the
  background, after the patch is in place (start-up work drops from seconds to
  a fraction of a second).
- **TP-Link account ignored for devices with no stored login.** When Home
  Assistant held neither credentials nor a credentials hash for a device, the
  configured `username` / `password` were not used and the log wrongly asked
  for them to be set.

### Added

- Once Home Assistant has started, tplink entries left in a setup error are
  reloaded once, so a device that lost the start-up race recovers on its own.

### Notes

- If you installed 1.1.0 or 1.1.1 and devices went unavailable after a restart,
  update and restart; if Home Assistant asks you to re-authenticate a device,
  do so once.

## 1.1.1 — 2026-12-01

### Fixed

- **Strips, dimmers and wall switches showing up as a plain plug**
  ([#2](https://github.com/tnummy/homeassistant-kasa-klap-fix/issues/2)). When
  Home Assistant reconnected to a saved IOT-family device over KLAP,
  python-kasa 0.10.x picked its type from the family name, which always means
  "plug", and only asked the device what it is on connections that started on
  XOR. An HS300 came up as one plug with no outlets, dimmers without
  brightness, and KS200M switches without their motion and light sensors. The
  component now asks the device first on every IOT connection, as later
  python-kasa does. Based on the approach in
  [#1](https://github.com/tnummy/homeassistant-kasa-klap-fix/pull/1) by
  Corey Donohoe (@atmos).

### Notes

- Verified on a KS200M and an HS210 reached through the XOR fallback (plain
  plug before, wall switch after). Not tested on an HS300 or a dimmer.
- **Behaviour change for devices that were wrongly created as a plug.** They
  now get their real type, which changes their entities in Home Assistant: a
  dimmer that appeared as `switch.<name>` becomes `light.<name>`, a strip gains
  its outlet entities, and a KS200M gains its motion and light sensors. The
  old entity goes unavailable, so update any automations, scripts or
  dashboards that point at it, and delete the stale entity. If the device
  still shows its old type, reload its entry, or remove and re-add it.
- No configuration changes are needed. Devices that already had the right
  type are not affected.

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
