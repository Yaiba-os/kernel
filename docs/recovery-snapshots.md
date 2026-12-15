# Recovery snapshots

The Recovery ISO provides read-only Btrfs snapshot creation and subvolume
listing. These commands are deliberately manual: they do not choose a disk,
mount a filesystem, or run automatically during upgrades.

## Preconditions

- Boot the independent Yaiba Recovery environment.
- Identify the intended Yaiba Btrfs filesystem before mounting it.
- Mount its **top-level tree** (`subvolid=5`) at a temporary mount point.
- The filesystem must already contain `@snapshots` as a Btrfs subvolume.
- The source argument is a relative path to an existing Btrfs subvolume below
  that top-level mount. Snapshot creation is read-only and refuses to replace
  an existing name.

## Commands

```sh
recovery snapshot list /mnt/yaiba
recovery snapshot create /mnt/yaiba @root before-upgrade-2026-12-15
```

`list` displays nested subvolumes below the selected top-level mount.
`create` writes a read-only snapshot to `@snapshots/<name>`.

This is a low-level Recovery primitive, not yet integrated with an installer,
Yaiba's upgrade flow, automatic health checks, or rollback activation. Do not
mark the snapshot-before-upgrade backlog item complete until those pieces and
an end-to-end QEMU test exist.
