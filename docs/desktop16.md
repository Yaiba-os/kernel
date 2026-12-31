# Desktop 16 validation candidate

The base is the Desktop 15 candidate from branch feat/desktop-15-tab-close.
The candidate has its own build inputs under packaging/desktop16. It leaves
updates/desktop.json and previously published deltas alone. Applying this
patch does not release code to installed systems.

## Reproduction and validation

On Debian 13, use the trusted Desktop 15 package whose SHA-256 is recorded in
packaging/desktop16/base.sha256. Use a regular account with Python 3, GTK 3
introspection, python3-gi-cairo, librsvg, liblua5.4-0, a C compiler, OpenSSL,
dpkg-deb and the desktop runtime dependencies.

```sh
scripts/build-desktop16 PATH_TO_DESKTOP_15_DEB
scripts/qa-desktop16 dist/yaiba-shell_*hyprland16_all.deb
bash tests/ci-update16.sh
```

The build verifies the package digest, replays a content delta against a
verified inventory, verifies the expected output, and checks that the exact
reviewed updater is packaged. It uses a fixed source timestamp. The CI job
runs the updater tests using a disposable package built from source. The
full GTK suite additionally needs the trusted base. No signing secret is
used in CI. The previous disk helper is only tested with synthetic inputs.

## Trust boundary

For the first 15 to 16 transition, verify the detached preview signature
and the independently distributed public key fingerprint before installing
the local Debian package. Older clients cannot enforce the new signature
policy. Do not advertise this candidate through the unsigned legacy feed.

Version 16 needs OpenSSL and an externally authenticated Ed25519 public key
in /etc/yaiba-desktop/release.pub. Both directory and key must be root-owned
and not group- or world-writable. The preview key must never be installed as
a permanent release key. If the key is missing, online checks stop safely.
Provision the actual publisher key through a separately trusted installation
image or an administrative configuration deployment. Keep the signing key
offline and outside this checkout.

On a release workstation, the following command writes a new local staging
directory. Review all deltas and confirm version ownership before signing.
Use an Ed25519 private key accessible only by its owner.

```sh
scripts/sign-desktop-index --key "$PUBLISHER_KEY" --output "$NEW_DIRECTORY" --days 14 "$REVIEWED_DELTA"
```

The staged directory contains desktop.json, desktop.json.sig and one file
per delta addressed by SHA-256. Publish the entire set together only after
release authorization. The verifier checks the signed bytes twice, before
download and again in the privileged client. It checks time bounds, target,
size and digest before applying changes. It does not implement threshold
signing, automatic key rotation, a trusted clock or full TUF. A stale but
unexpired index may delay an upgrade. A requested local rollback can install
an older updater without signature enforcement.

## Interrupted update

Online upgrades through the new updater write the backup, synchronize the
directory, then commit a pending record before invoking the package manager.
The recovery button requires confirmation. Recovery validates both versions
and the backup, finalizes an intact target or restores the known previous
package after an incomplete install. It refuses unrelated package versions.
This covers the desktop package, not arbitrary system changes. The manual
first install does not run this transaction. Do not run two package managers
concurrently. If the package manager itself cannot start, use the system
recovery environment before trying the updater.

## Remaining checks

Use the installed desktop under Hyprland on a disposable machine. Capture
the following without other package operations. The live probe does not
collect filenames, SSIDs, hardware serials, clipboard contents or keypresses.
The frame sample is a GTK test window and does not measure compositor FPS.

```sh
/usr/bin/python3 -I tests/desktop-live16.py --frames 30
/usr/bin/python3 -I tests/desktop-live16.py --observe 259200 > desktop-72h.jsonl
```

Test Intel, AMD and NVIDIA independently. Include VMware, a laptop with AC
and battery, Wi-Fi, Bluetooth, suspend/resume, unplugging an external display,
mixed scale, screen reader navigation and Persian keyboard use. Record boot
and login time separately. Check end-to-end rendering and missed frames on a
real compositor. Validate cold boot and deliberate power interruption only
in a disposable test VM with a restorable disk. The application-level crash
tests do not exercise storage hardware or the boot chain.
