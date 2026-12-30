# YAIBA Software Update

Software Update manages the `yaiba-shell` desktop package. It does not install
the OS, partition disks, replace the Linux kernel or upgrade Debian dependencies.
Live changes, including backups, disappear when the machine restarts.
For persistence, apply the update while booted from the installed YAIBA system.

## First use

On an unmodified RC2, Preview 7, Desktop 8 or Desktop 9, run these commands
from the YAIBA terminal as your regular user. Choose a new checkout directory.

```sh
git clone --depth 1 https://github.com/Yaiba-os/kernel yaiba10
./yaiba10/scripts/update-desktop --gui
```

Select **Install Desktop 10**. Installed accounts authorize through sudo
in a terminal. The official Live session uses its existing passwordless sudo.
No password is collected by the graphical application. The bootstrap includes
the previous updates, so no intermediate install is needed.

For the optional offline disc, keep the boot image connected, attach the
update as a second CD/DVD and use an empty /mnt directory.

```sh
sudo mount -L YAIBA_UPDATE10 /mnt
sh /mnt/install
```

Close the updater before running `sudo umount /mnt`. For a text console use
`sh /mnt/install --cli` or run `./scripts/update-desktop` from the checkout.
Add `--check` to verify and build without installing, or use
`--output ./yaiba-shell-10.deb` to write a new package. Manually installing
that package bypasses the updater's backup step.

## Install and restore

After an installation or a restore, save work, press **Super+Shift+E**,
choose **Log out** and run `yaiba-session` at the console. Check
`dpkg-query -W yaiba-shell` for the installed version. After the initial
Desktop 10 bootstrap, use Software Update to install Desktop 11. The
version should then end in `hyprland11`.

Open **Settings → Software Update**, **Control Center → Setup → Software
Update**, or run `yaiba-update`. Opening the window checks GitHub. Click
the install button to download the offered delta. No background service,
timer or unattended installation is enabled. If the machine is offline,
use **Check again** or select **Restore Desktop …** to use the previous
local package. Confirm before restoring. Returning to Desktop 9 or earlier
removes this UI. Keep the bootstrap disc or checkout to install it again.

Before an upgrade, the helper verifies the stock files and builds the
previous package. After a successful transaction it retains one copy in
`/var/lib/yaiba-desktop/previous.deb`. Installed systems use APT with
removals and dependency downloads disabled, preserving the existing
[snapshot hooks](recovery-snapshots.md). Live sessions use dpkg.
If installation changes the package and fails its checks, the helper
attempts to restore the prior package. If that fails, check
`/var/lib/yaiba-desktop/recovery.deb` and the package manager state.
Keep independent backups. Avoid shutting down during package changes.

For local modifications the updater stops. Check the reported files
against the original package and preserve customizations separately.
A package rollback does not revert personal settings, unrelated packages
or disk contents.

## Desktop 11 input and clipboard

The Windows key is Super. Super+E opens Files, Super+Tab shows Task view,
Alt+Tab cycles windows and Alt+F4 requests close. In the foot terminal use
Ctrl+Shift+C and Ctrl+Shift+V. Ctrl+C still interrupts terminal jobs.

In Files and Project Files, click once to select and double-click to open.
Use Ctrl or Shift to select multiple items. Right-click for actions.
Middle-click a folder in Files for a new tab. Mouse buttons 8 and 9 go
back and forward. Ctrl+Tab switches tabs. F2 renames a single selection,
Ctrl+Shift+N creates a folder and Delete asks before trashing a single item.
Ctrl+A selects visible entries on the current page, skipping Quick access
links. Search fields retain their text shortcuts.

Ctrl+C, Ctrl+X and Ctrl+V use wl-clipboard. Copy offers local file URIs.
Only an outstanding YAIBA cut can trigger a move in Files. A foreign file
list is copied. Use Copy across drives. Paste never replaces existing
items. An interrupted group transfer may leave some items at the target.
Check both folders before retrying.

### Windows and VMware Workstation

The default Workstation shortcuts are Ctrl+G to capture input and Ctrl+Alt
to release it. YAIBA uses a software cursor for VMware SVGA. The native
Wayland host clipboard and drag-and-drop depend on VMware support.
This update provides an explicit shared folder workflow.

1. In VMware Settings → Options → Shared Folders, enable sharing and add
   a dedicated empty Windows folder with share name **YAIBA**. Enable
   write access only if you intend to send files to Windows.
2. Select **VMware share** in the Files sidebar. If vmhgfs-fuse is missing,
   run `sudo apt update && sudo apt install open-vm-tools fuse3` in the
   guest, review the package transaction and try again. This optional
   step needs Debian network access. Desktop 11 does not install these packages.
3. Copy files in either direction via this folder. For text from Windows,
   save a UTF-8 .txt file there and right-click it in Files → **Copy text
   from file**. For text to Windows, copy in YAIBA, open the share and use
   **Folder actions → Paste text as file…**. The limit is 1 MiB. The file
   remains on the host until you delete it. No clipboard sync runs in the
   background.

YAIBA uses an existing mount at /mnt/hgfs/YAIBA or mounts only the named
share at ~/VMware-YAIBA as your user. For the latter, leave the folder
before running `fusermount3 -u "$HOME/VMware-YAIBA"` to disconnect.

## Using the update

Home adapts the folder grid and sidebar to the window. The tab strip
appears when you open a second tab with Ctrl+T. Reopening Files resumes
a canceled search. Dev Center stacks its cards on narrower windows.
The desktop watches appearance settings and falls back to polling if
a directory monitor cannot be created.

Select Home or Workspace in the top bar, or press Super+1 or Super+2.
Files and Dev Center open maximized with the dock and top bar accessible.
The shell uses monochrome outline icons and shorter transitions. Workspace
keeps the original summit and changes its lighting at 05:00, 11:00, 15:00,
17:00 and 20:00 using the guest clock. No location service is required.

VMware uses a default scale of 1. Run `yaiba-hd` for a temporary 1920×1080
preset at 100% on one compatible output. It requires an advertised mode
near 60 Hz. Restart the session to restore the default. The preset does
not enable hardware acceleration.

## Update channel and trust

The client trusts the repository maintainers and HTTPS for the fixed
`raw.githubusercontent.com/Yaiba-os/kernel/main/updates/` channel.
The index and content-addressed deltas come from the same origin. SHA-256
checks detect mismatches. There is no independent release signature.
Protect the branch and only install from a checkout you trust.

Desktop 10 is the initial channel version. Desktop 11 is a delta from 10. The first install uses the local desktop8
and desktop9 templates with the installed package, plus desktop10 files.
The desktop8 directive `@reuse A B N` copies N unchanged lines from one-based
line A of RC2 or B of Preview 7. The desktop9 form `@reuse A N` uses verified
Desktop 8 bytes. The GUI repository and full images stay separate.

Future maintainers can generate a delta with
`./scripts/build-desktop-delta OLD NEW updates` using two extracted packages
with valid update-state.json inventories. Stage NEW with the same layout,
modes, links and control template as OLD. Call `updater.metadata` from
`packaging/desktop10/updater.py` to refresh its inventory and version.
The generator reproduces the destination before writing the candidate
index and payload. Review and test both files before publishing together.
Only changed lines and ranges referencing local files are needed. The
client checks the offer again, downloads the selected payload as an
unprivileged user, verifies digests and repacks the local allowlisted
files. For a different layout or dependency set prepare a fresh installer.
A missing delta is reported separately from an up-to-date system.

## Checks

Run `python3 -B -m unittest discover -s tests`. To test GTK layout on
a supported older system with an active GTK 3 session, run

```sh
work=$(mktemp -d)
./scripts/update-desktop --output "$work/shell.deb"
dpkg-deb -x "$work/shell.deb" "$work/root"
/usr/bin/python3 -B tests/check-desktop-layout.py "$work/root"
```

These checks use offscreen GTK windows and sample project data.
They do not measure compositor performance or validate VMware graphics.

For Desktop 11 run `/usr/bin/python3 -B tests/check-desktop-input.py ROOT`
with an extracted Desktop 11 package and a GTK display. It uses temporary
files, GTK events and fixtures for the clipboard processes and VMware mount.
Verify real pointer capture, file exchange and text paste on Workstation
separately before claiming host integration.

## Desktop 12 (intermediate delta)

Super+Tab lists mapped terminals on the current workspace first, then recently
focused terminals elsewhere (120 seconds), remaining terminals, recently
closed project folders and other applications. Super+3 selects the preferred
open project terminal. Alt+Tab retains the compositor's usual behavior.
Reopen starts a fresh shell in the launch folder. No commands are replayed.
Turn on automatic cleanup from the Workspace broom or Task view. It forgets
the setting at logout. Only an untouched, unfocused standby launcher can
receive this request. A running shell, another terminal application, an
isolated shell and a project service have no cleanup channel.

The 11→12 delta can only update existing files. Install both packages for
browser defaults and Live progress. Build both using
`scripts/build-desktop12 PATH_TO_RC2_SHELL_DEB`. Use the same trusted
source package for the Desktop 13 build.
In a Debian 13 test VM use `dpkg-deb -x PACKAGE ROOT` on the shell and run
`/usr/bin/python3 -B tests/check-desktop12.py ROOT` with GTK 3, Zsh, librsvg,
and liblua5.4. The Lua API is stubbed. Repeat the two GTK tests above with
a display. Test Firefox launch and user overrides in a real session.

The Live helper publishes only a random run id and named phase in /run.
Disk review, typed confirmation and passwords still use an interactive
TTY. The progress bar counts verified stage transitions, not elapsed time.
A Live runtime update does not alter the source filesystem on the medium.
Install the packages again on the target or rebuild the Live image.

## Desktop 13 R2 preview

Use the shell, integration 13-2 and Dev Dashboard yaiba2 on Debian 13 amd64.
The frozen updater can replace shell
files only. The companion installs the small native standby helper, tmux,
Firefox ESR integration and the Live disk helpers. The browser remains
overridable via the user's MIME associations. For a fresh install use the
new medium. Updating an ephemeral Live session leaves its source unchanged.

Build from the trusted RC2 hyprland6 package with a C compiler and dpkg-dev.
The existing 10→11 delta is preserved. Keep all earlier payloads on the
channel. Review and sign the channel separately before any publication.

```sh
scripts/build-desktop13 "$rc2_deb"
cargo fetch --locked
cargo test --locked --offline --all-features
scripts/build-devdash-deb.sh
scripts/test-devdash-package.sh
mkdir -p build/test13
for f in dist/yaiba-shell_*hyprland13_all.deb dist/yaiba-desktop-integration_13-2_amd64.deb; do
    dpkg-deb -x "$f" build/test13
done
/usr/bin/python3 -B tests/check-desktop13.py build/test13
/usr/bin/python3 -B -m unittest discover -s tests
for scale in 1 2; do
    for test in check-desktop-layout check-desktop-input check-installer-ui; do
        TEST_SCALE=$scale /usr/bin/python3 tests/wayland-fixture.py /usr/bin/python3 -B "tests/$test.py" build/test13
    done
done
```

The fixture provides a mock Wayland peer for offscreen GTK checks. Validate
a real session separately. Super+Tab prioritizes the active terminal,
terminals focused within 120 seconds, other mapped terminals, disconnected
sessions and other windows. Super+3 follows a moved project terminal.
Super+Return works independently of the shell. Rapid Alt+Tab presses
cycle through a fixed set while switching. A fresh switch starts in MRU
order with terminal priority. Resume attaches to the same tmux server.
A new shell does not replay commands or restore exited programs.
Logout, reboot and a lost tmux server can end a session.

Auto cleanup is opt-in. It sends a one-shot request only to an untouched
standby with known focus history after more than two minutes away. The
first keystroke retires this channel. Keep running services separate.
Dev Center shows active services first. Look up an idle service and press
Enter to review starting it. Economy is optional for matching transient
user units with no custom resource limits. Stop task targets only the
owned process group. Per-window usage samples the client PID.

Super+I opens the Live form. Progress is phase-based. Confirm only a
separate all-zero disk of at least 8 GiB. Input travels on stdin. The UI
can close and observe the installation again in this boot. Cancellation is
available before writes. Do not interrupt partitioning or boot setup.
The disk is unencrypted and occupies the entire device. Secure Boot,
dual boot, physical GPU behavior and VMware timing require separate review.

### R2 shutdown and service load

This revision keeps the shell at 13. A shell-only update cannot deliver
these changes. Use the rebuilt medium for Live. On an existing installation
review the three local packages with APT, then reboot after saving work.
Already running project units retain their original slice until restarted.

A Live-only generator checks the boot flag, marker, overlay, ISO and
SquashFS mounts before changing the shutdown order. It defers release of
the medium holding the root loop device. A oneshot prepares a private
shutdown root with the system's own systemd-shutdown binary and libraries.
An existing exit environment takes precedence. A separate final hook
detaches virtio GPUs after session teardown. It skips non-virtio GPUs.

Project services started by yaiba-dev run at nice 8 in a common user slice
with CPU and I/O weights of 20 and a soft memory threshold of 60%. A weight
is relative to competing cgroups. MemoryHigh requests reclaim and throttling
when supported. These settings neither reserve memory nor guarantee freedom
from OOM. No unrelated process is killed. Status requests now query groups
of up to 64 unit names. The daemon accepts up to 32 simultaneous workers.

In a disposable R2 guest with user systemd, python3-gi and at least 1.8 GiB
of RAM, extract the previous Dev Dashboard package to an empty directory.
Run the following as a regular user. The supplied binaries must be trusted.

```sh
dpkg-deb -x "$previous_devdash_deb" "$old"
systemd-run --user --scope --slice=app.slice /usr/bin/python3 -u \
    tests/check-service-load.py "$old/usr/bin/yaiba-dev" /usr/bin/yaiba-dev
```

The check uses six CPU workers with 96 MiB buffers and six inactive entries.
It compares medians of five CLI service lists after a warm-up, checks a
16 ms GLib timer and exercises overload recovery using 36 connections.
Deliberately closed sockets can log broken pipes. The GLib probe measures
timer dispatch, not frame rate. Run on an otherwise idle host for comparisons.

For Live QA confirm that the preparation service is active, that
/run/initramfs/shutdown is executable and that the medium has
DefaultDependencies=no. Test cancelling shutdown, then confirm poweroff
under load. Test reboot separately. Check the serial log for failed mounts,
busy loop devices and virtio queue warnings. A reboot watchdog may stay
armed until reset. Confirm that installed boots skip the Live generator.
