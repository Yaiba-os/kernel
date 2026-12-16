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
`create` writes a read-only snapshot to `@snapshots/<name>`. It rejects
absolute/traversal source paths and unsafe names, requires `@snapshots` to be
the direct subvolume at the top level (not a symlink redirect), and refuses to
replace any existing destination entry, including a dangling symlink.

This is still a low-level Recovery primitive, not integrated with an installer
or Yaiba's upgrade flow. It does not run health checks or activate a rollback.
Do not mark the snapshot-before-upgrade backlog item complete until those
pieces and an end-to-end QEMU test exist.


## Preflight check

Before planning a snapshot, validate the selected top-level mount and source
subvolume without changing the filesystem:

```sh
recovery snapshot check /mnt/yaiba @root
```

`check` verifies that the mount exposes the Btrfs top-level tree (root ID 5),
that the source exists as a Btrfs subvolume, and that `@snapshots` exists as a
separate Btrfs subvolume at the direct top level. It does not create files,
reserve space, or guarantee that a later snapshot will succeed (for example,
available space or mount state may change after the check).
