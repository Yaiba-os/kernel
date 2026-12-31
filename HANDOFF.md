# Handoff

Read AGENTS.md first. Keep generated files under build/ and dist/.
Use docs/backlog.md for open work. Keep this handoff under 100 lines.

## Desktop 16 · local hardening candidate

- Base 02bb32c includes the 13→14 resize and 14→15 tab deltas.
  Build offline from the pinned Desktop 15 deb. See docs/desktop16.md.
- Verify scripts/qa-desktop16 and tests/ci-update16.sh. Signatures use
  a separately provisioned publisher key. No production key or release.
- The package journal covers future upgrades through the new updater,
  not the first manual install. Keep the public update channel unchanged.
- Next check Hyprland, 72h stability, GPU and physical device support,
  accessibility with users and power interruption in a disposable VM.
  Verify key provisioning before publishing. Keep build outputs local.

## Desktop 13 R2 · unsigned amd64 preview

- Build the base shell and integration 13-2 with scripts/build-desktop13
  from trusted RC2 hyprland6. Build yaiba-devdash yaiba2 separately. See
  docs/desktop-update.md. Preserve all published deltas and prior bootstrap.
- R2 uses shell 13. Its service backend and Live teardown require the
  companion packages and a rebuilt medium. Earlier R2 QA covered QEMU
  shutdown, service load, GTK fixtures and BIOS/UEFI installation.

## Desktop 11 input and clipboard

- Settings → Software Update offers the 10 to 11 delta. Preserve both the
  original bootstrap and published deltas. Only changes go in updates/.
- Mouse selection, keyboard actions, wl-clipboard file transfers and an
  optional VMware share use the same Files controller. See the update guide.
- Verified offscreen GTK, isolated dpkg upgrade and rollback, Lua with
  stub dispatchers and simulated clipboard and mount. Next test VMware
  SVGA input and the YAIBA host share with vmhgfs-fuse in a disposable VM.
  Native Windows clipboard sync remains dependent on VMware Wayland support.

## Desktop 10 Software Update

- scripts/update-desktop --gui bootstraps unmodified hyprland6–9 directly.
  Includes Desktop 9 responsive Files, search resume and appearance fixes.
  Keep desktop8 and desktop9 recipes intact. See docs/desktop-update.md.
- Settings and Control Center Setup launch yaiba-update. Channel starts at
  10. Future same-layout updates use the delta builder.
  HTTPS and branch trust only. No independent release signature.
- Keep the GUI private. Test sudo, HTTPS and reboot persistence in a VM.

## Current milestone

- Desktop 0.2.0-rc2 for amd64. Debian 13, Hyprland 0.55.2, separate
  Yaiba-os/GUI package 0.5.0-1+workspace2.hyprland6. Recovery stays at
  0.1.0. Preserve v0.1.0 and its assets. The RC2 source integration is
  separate from the ISO release. Use the private RC2 GUI patch as described
  in docs/desktop-release.md when preparing the sibling checkout.
- Final local ISO SHA-256
  d75f5d373ba4b9e80b63368e2ef81b4ba04f487135b6d147829840413f4a34ec
- Keep the private GUI history out of public assets. See docs/desktop-release.md.
- This build used a verified RC1 root in an isolated Debian VM, updated
  packages, packaging/live/configure, scripts/assemble-desktop.sh and
  scripts/verify-desktop-iso.sh. The Rust binaries, ALLP 0.6.11 package
  and independent Recovery payload are unchanged. ALLP timer stays off.
- Live-config creates an ephemeral account with passwordless sudo on the
  live medium. The actual account and boot=live matter in 9980-yaiba.
  Session exit falls back to the shell. Installed systems use a personal
  account at tty1, a locked root password and first-run Control Center.

## RC2 baseline verification

- All five boot entries exercised in QEMU across BIOS and OVMF. Desktop,
  software rendering, live console, local Recovery and serial Recovery.
  yaiba-check passed in the graphical Live session.
- Blank 8 GiB virtual disk install with both GRUB targets. A second install
  was refused. APT pre/post hooks ran in the installed root, then Live
  restored a read-only Btrfs point, retained the former root and preserved
  the home marker. Booted this restored disk to BIOS login and UEFI desktop.
- 128 GUI tests, six GTK tests, 16 styles, 20 icons, daemon fixtures and
  ten disk guard tests passed. Live checks covered project isolation,
  a real user service, WAV decoding to a fake sink, Nix profile changes
  and a local offline derivation. A privileged NetworkManager test used the
  GUI adapter to connect, ping and disconnect a local WireGuard peer.
- Two graphical Live poweroffs reached power down with a virtio-gpu queue
  warning. Plain VGA console poweroff reported a busy Live loop device.
  Preserve these observations for physical graphics and shutdown testing.
- APT hooks exclude direct dpkg and ALLP. Snapshots exclude home and ESP.
  Keep separate backups. No automatic pruning, encryption or dual boot.

## Next step

- Run scripts/build-desktop-live.sh with a clean sibling GUI checkout in
  a networked disposable Debian 13 VM. It needs Rust 1.88+, the musl target
  and both GRUB platforms. Moving archives may change package versions.
  Regenerate manifests, sources and checksums for new bytes and repeat QA.
- Review hardware, shutdown, audio output, external network and VPN,
  user authorization and real project dependencies. Use disposable devices.
- The RC2 Debian source pool was staged and verified against 1,703 records
  from signed indexes. Review the final distribution set with the notices.
  Only use an authorized existing release key on a trusted signing host.
  The candidate is unsigned and lacks Secure Boot support.
