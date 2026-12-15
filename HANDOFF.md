# Handoff

Start each session by reading `AGENTS.md`, this file, and the next item in
`docs/backlog.md`. Work on one backlog item per session. Update this file at
session end; keep it under about 100 lines. Build products stay out of git.

## Current state

- Yaiba OS is a Debian 13 (trixie) beta, version 0.1.0.
- Recovery ISO: `./scripts/build-iso.sh` builds
  `dist/yaiba-recovery-0.1.0-amd64.iso` from SHA-256-pinned Debian inputs.
  Boot-tested in QEMU/OVMF: Rust PID 1, `/dev` and `/proc`, shell,
  `yaiba status`, and clean poweroff.
- Combined live ISO: `./scripts/build-debian-live.sh` builds
  `dist/yaiba-debian-amd64.iso` with live Yaiba, ALLP, zsh configuration and
  independent Recovery kernel/initramfs. Previously BIOS and UEFI boot-tested.
- ALLP self-update timer runs weekly. Do not run `allp upgrade` automatically
  until snapshot-before-upgrade is implemented.
- `yaiba-devdash` Debian package was built and installed on the development
  host. `yaiba-devd.service` was enabled and started with systemd --user;
  systemd reported `active (running)`, and `yaiba-dev ping` returned
  `{"api_version":1,"status":"ready"}`. The package smoke test passed
  package contents, CLI help, daemon startup, ping, and socket permissions.
  The dashboard UI is not implemented; the desktop preview is packaged
  separately and is not integrated into the live image.
- Recovery has a Btrfs rollback demo using a temporary loopback disk only.

## Completed: Recovery snapshot primitives

- Added `src/bin/recovery/snapshot.rs` and wired commands in
  `src/bin/yaiba-recovery.rs`.
- `recovery snapshot list <mount>` lists nested Btrfs subvolumes and snapshots
  using `btrfs subvolume list -a -o`.
- `recovery snapshot create <mount> <source> <name>` creates read-only
  snapshots under the existing `@snapshots` subvolume.
- Both commands require a Btrfs top-level mount (root ID 5), an existing
  `@snapshots` subvolume, and an existing source subvolume.
- They do not mount disks, select devices, or alter the default subvolume.
- `cargo check --locked --bin yaiba-recovery` passed.
- `cargo fmt --check` passed after running `cargo fmt`.
- Recovery ISO rebuilt successfully and boot-tested in QEMU/OVMF.
- Tested using a disposable 512 MiB Btrfs disk:
  - Listed `@root`, `@snapshots`, and nested snapshots.
  - Created a read-only snapshot successfully.
  - Verified `ro=true` and preserved file contents.
  - Confirmed writes fail with `Read-only file system`.
  - Confirmed duplicate snapshot names are rejected.
- No real system disk was used.

## Completed: yaiba-dev daemon packaging

- Built `dist/yaiba-devdash_0.1.0-1+yaiba1_amd64.deb` with
  `./scripts/build-devdash-deb.sh`.
- `./scripts/test-devdash-package.sh` passed package contents, CLI help,
  daemon startup, ping, and Unix socket permission checks.
- Installed the package with APT on the development host.
- Enabled and started `yaiba-devd.service` using systemd --user; verified
  `active (running)` and `yaiba-dev ping` returned API version 1 / ready.
- Packaging and local daemon operation are verified; no dashboard UI exists
  yet.

## Next work

- Connect system status widgets to data from `yaiba`.
- Integrate snapshot creation before every system upgrade.
- Add post-upgrade health checks and a visible rollback workflow.
- Do not enable automatic upgrades until snapshot integration is tested.

## Important constraints / gotchas

- Rust 1.85 from Debian 13 is too old for this codebase; use rustup Rust 1.88+.
- Recovery ships its own kernel and initramfs; it does not mount the installed
  system automatically.
- Recovery ISO is UEFI-only unless `grub-pc-bin` is available at build time.
- The live-build tree `build/debian-live` is root-owned. A failed/interrupted
  build may require clearing stale `chroot/`, `binary/`, and `.build` stage
  markers while preserving caches.
- When unpacking/remastering `filesystem.squashfs`, preserve root ownership
  and sudo's setuid bit; do the operation as root.

## Not done

- Installer and on-disk Yaiba Btrfs layout.
- Snapshot-before-upgrade integration, post-upgrade health checks, and actual
  rollback activation/default-subvolume switching.
- Desktop integration in the live image, first-run setup, isolation, system
  status widgets, agent dashboard, VPN/media manager, and Yaiba OS license.
