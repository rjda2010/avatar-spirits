#!/bin/bash
# Run with a Python environment containing requirements.txt and PyInstaller 6.22.3.
set -euo pipefail
cd "$(dirname "$0")/.."
output="${1:-$PWD/dist}"
mkdir -p "$output"
output="$(cd "$output" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
python -m PyInstaller --clean --noconfirm --distpath "$work/dist" --workpath "$work/build" launchers/spirits-mac.spec
app="$work/dist/Avatar Spirits.app"
codesign --verify --deep --strict --verbose=2 "$app"
archive="$output/Avatar-Spirits-macOS-Apple-Silicon.zip"
ditto -c -k --norsrc --keepParent "$app" "$archive"
ditto -x -k "$archive" "$work/unpacked"
app="$work/unpacked/Avatar Spirits.app"
codesign --verify --deep --strict "$app"
mkdir -p "$work/home"
HOME="$work/home" "$app/Contents/MacOS/Avatar Spirits" --check-package
echo "Ready: $archive"
