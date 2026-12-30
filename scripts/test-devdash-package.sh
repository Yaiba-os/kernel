#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
package=${1:-dist/yaiba-devdash_0.1.0-1+yaiba2_amd64.deb}

[[ -f "$package" ]] || { echo "Package not found: $package" >&2; exit 1; }
for command in dpkg-deb grep stat; do
    command -v "$command" >/dev/null || { echo "Required tool: $command" >&2; exit 1; }
done

work=$(mktemp -d "${TMPDIR:-/tmp}/yaiba-devdash-test.XXXXXXXX")
daemon_pid=
cleanup() {
    if [[ -n "$daemon_pid" ]]; then
        kill "$daemon_pid" 2>/dev/null || true
        wait "$daemon_pid" 2>/dev/null || true
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT

root="$work/root"
runtime="$work/runtime"
mkdir -p "$root" "$runtime"
chmod 700 "$runtime"
dpkg-deb --extract "$package" "$root"

binary="$root/usr/bin/yaiba-dev"
unit="$root/usr/lib/systemd/user/yaiba-devd.service"
test -s "$root/usr/lib/systemd/user/yaibaprojects.slice"
[[ -x "$binary" ]] || { echo 'Package is missing executable yaiba-dev.' >&2; exit 1; }
[[ -f "$unit" ]] || { echo 'Package is missing yaiba-devd.service.' >&2; exit 1; }

package_name=$(dpkg-deb --field "$package" Package)
architecture=$(dpkg-deb --field "$package" Architecture)
[[ "$package_name" == yaiba-devdash ]] || { echo "Unexpected package name: $package_name" >&2; exit 1; }
[[ "$architecture" == amd64 ]] || { echo "Unexpected architecture: $architecture" >&2; exit 1; }

dpkg-deb --contents "$package" | grep -F 'usr/bin/yaiba-dev' >/dev/null
dpkg-deb --contents "$package" | grep -F 'usr/lib/systemd/user/yaiba-devd.service' >/dev/null
grep -F 'ExecStart=/usr/bin/yaiba-dev daemon' "$unit" >/dev/null
"$binary" --help >/dev/null

export XDG_RUNTIME_DIR="$runtime"
"$binary" daemon >"$work/daemon.log" 2>&1 &
daemon_pid=$!

ready=false
for _ in $(seq 1 50); do
    if "$binary" ping >"$work/ping.json" 2>/dev/null; then
        ready=true
        break
    fi
    if ! kill -0 "$daemon_pid" 2>/dev/null; then
        cat "$work/daemon.log" >&2
        echo 'yaiba-dev daemon exited before becoming ready.' >&2
        exit 1
    fi
    sleep 0.1
done

[[ "$ready" == true ]] || {
    cat "$work/daemon.log" >&2
    echo 'yaiba-dev daemon did not answer ping within five seconds.' >&2
    exit 1
}
grep -F '"status": "ready"' "$work/ping.json" >/dev/null || {
    cat "$work/ping.json" >&2
    echo 'yaiba-dev ping returned an unexpected response.' >&2
    exit 1
}
grep -F '"api_version": 1' "$work/ping.json" >/dev/null || {
    cat "$work/ping.json" >&2
    echo 'yaiba-dev ping returned an unexpected API version.' >&2
    exit 1
}

socket="$runtime/yaiba/devd.sock"
[[ -S "$socket" ]] || { echo 'Daemon socket was not created.' >&2; exit 1; }
mode=$(stat -c '%a' "$socket")
[[ "$mode" == 600 ]] || { echo "Expected socket mode 600, got $mode." >&2; exit 1; }

echo 'PASS: package contents, systemd unit, CLI help, daemon startup, ping, and socket permissions.'
