#!/bin/bash
# Independent signature and recovery checks. No secret, repository package or network required.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export HOME="$work/home"
mkdir -p "$HOME" "$work/root/usr/share/yaiba-shell"
cp packaging/desktop16/updater.py "$work/root/usr/share/yaiba-shell/"
printf '%s\n' '/* Temporary CI fixture */' >"$work/root/usr/share/yaiba-shell/style.css"
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/python3 - "$work/root" <<'PY'
from pathlib import Path
import sys,json
sys.path.insert(0,'packaging/desktop16')
import updater as u
delta=json.loads(Path('packaging/desktop16/delta.json').read_text())
assert delta['from']==15 and delta['to']==16
assert delta['result']==Path('packaging/desktop16/target.sha256').read_text().strip()
assert delta['changes']['usr/share/yaiba-shell/updater.py']['sha256']==u.sha(Path(u.__file__).read_bytes())
u.metadata(Path(sys.argv[1]),16,"""Package: yaiba-shell
Version: @VERSION@
Architecture: all
Maintainer: QA <qa@localhost>
Description: Disposable software update test fixture
""")
PY
/usr/bin/python3 -B tests/check-update16.py "$work/root"
openssl genpkey -algorithm ED25519 -out "$work/test.pem"
openssl pkey -in "$work/test.pem" -pubout -out "$work/test.pub"
scripts/sign-desktop-index --key "$work/test.pem" --output "$work/release" packaging/desktop16/delta.json
openssl pkeyutl -verify -pubin -inkey "$work/test.pub" -rawin -in "$work/release/desktop.json" -sigfile "$work/release/desktop.json.sig"
for f in tests/{check-quality16,check-update16,check-interaction16,desktop-load,bench-files16}.py scripts/{build-desktop16,sign-desktop-index}; do
  /usr/bin/python3 -c 'import sys; compile(open(sys.argv[1],"rb").read(),sys.argv[1],"exec")' "$f"
done
