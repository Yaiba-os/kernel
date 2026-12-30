#!/usr/bin/env bash
# Read-only static checks on the final bytes. Boot tests remain separate.
set -euo pipefail
iso=$(realpath "${1:?pass ISO path}")
(cd "$(dirname "$iso")" && sha256sum -c "$(basename "$iso").sha256")
work=$(mktemp -d)
trap 'chmod -R u+w -- "$work" && rm -rf -- "$work"' EXIT
cd "$work"
xorriso -indev "$iso" -report_el_torito plain -report_system_area plain >layout
grep -q BIOS layout
grep -q UEFI layout
grep -q GPT layout
xorriso -osirrox on -indev "$iso" -extract /live live -extract /boot/grub/grub.cfg grub.cfg -extract /SHA256SUMS SHA256SUMS
sha256sum -c SHA256SUMS
grub-script-check grub.cfg
test "$(grep -c '^menuentry ' grub.cfg)" = 5
for f in vmlinuz initrd.img recovery-linux recovery-initramfs.gz filesystem.squashfs filesystem.packages; do test -s "live/$f"; done
fs=live/filesystem.squashfs
unsquashfs -cat "$fs" usr/share/doc/yaiba-live/packages.tsv | cmp - live/filesystem.packages
unsquashfs -cat "$fs" usr/lib/os-release | grep -Fx 'ID=yaiba'
unsquashfs -cat "$fs" usr/lib/os-release | grep -Fx 'VERSION_ID="0.2.0-rc2"'
unsquashfs -cat "$fs" usr/share/doc/yaiba-live/copyright | grep -Fx 'MIT License'
grep -Fx $'yaiba-shell\t0.5.0-1+workspace2.hyprland13' live/filesystem.packages
grep -q "^firefox-esr[[:space:]]" live/filesystem.packages
grep -q "^tmux[[:space:]]" live/filesystem.packages
grep -Fx $'yaiba-desktop-integration\t13-2' live/filesystem.packages
grep -Fx $'yaiba-devdash\t0.1.0-1+yaiba2' live/filesystem.packages
unsquashfs -lln "$fs" >metadata
grep '^drwxr-xr-x 0/0 .* squashfs-root$' metadata
grep '^.rwsr-xr-x 0/0 .*usr/bin/sudo$' metadata
for f in usr/bin/{yaiba,yaiba-session,yaiba-dev,Hyprland} usr/local/bin/yaiba-start usr/local/sbin/{yaiba-disk,yaiba-setup} usr/bin/yaiba-isolate usr/lib/yaiba-desktop/{standby,yaiba-disk,prepare-shutdown} usr/lib/systemd/system-generators/yaiba-live usr/lib/systemd/system-shutdown/yaiba-virtio usr/lib/live/config/9980-yaiba; do
    grep "^-rwxr-xr-x 0/0 .*squashfs-root/$f$" metadata
done
if grep -E 'squashfs-root/(tmp/[^/]+|root/\.ssh|etc/ssh/ssh_host_.*key|home/[^/]+)$' metadata; then
    echo 'Unexpected build or identity data' >&2
    exit 1
fi
printf 'PASS: ISO layout, GRUB, hashes, root ownership and desktop entries\n'
for pkg in yaiba-shell yaiba-desktop-integration yaiba-devdash;do
    sums=var/lib/dpkg/info/$pkg.md5sums
    unsquashfs -cat "$fs" "$sums" >"$pkg.list"
    test -s "$pkg.list"
    awk '{print $2}' "$pkg.list" >"$pkg.paths"
    grep -Eq '^usr/' "$pkg.paths"
    if grep -Ev '^usr/[[:alnum:]_+.@/-]+$' "$pkg.paths" || grep -F '..' "$pkg.paths"; then exit 1;fi
    unsquashfs -no-progress -d "$pkg.tree" -extract-file "$pkg.paths" "$fs"
    (cd "$pkg.tree"; md5sum --quiet -c "../$pkg.list")
done
echo 'PASS: desktop files match dpkg metadata'
