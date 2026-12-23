#!/bin/bash

set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
label=local.rex-hotkey
domain="gui/$(id -u)"
service="$domain/$label"
binary_dir="$HOME/.local/share/rex-hotkey"
binary="$binary_dir/rex-hotkey"
checksum="$binary_dir/source.sha256"
plist="$HOME/Library/LaunchAgents/$label.plist"

mkdir -p "$binary_dir" "$(dirname "$plist")"
source_hash="$(shasum -a 256 "$script_dir/main.swift" | cut -d ' ' -f 1)"
temporary=$(mktemp -d "$binary_dir/build.XXXXXX")
trap 'rm -rf "$temporary"' EXIT

changed=false
if [ ! -x "$binary" ] || [ ! -f "$checksum" ] || [ "$(cat "$checksum")" != "$source_hash" ]; then
    /usr/bin/swiftc -O "$script_dir/main.swift" -o "$temporary/rex-hotkey"
    changed=true
fi

cp "$script_dir/$label.plist" "$temporary/$label.plist"
/usr/bin/plutil -replace ProgramArguments -array "$temporary/$label.plist"
/usr/bin/plutil -insert ProgramArguments.0 -string "$binary" "$temporary/$label.plist"
/usr/bin/plutil -lint "$temporary/$label.plist"
if ! cmp -s "$temporary/$label.plist" "$plist"; then
    changed=true
fi

# Migrate the old service before registering the new shortcut.
/usr/bin/python3 "$script_dir/remove-service.py"

if "$changed" && launchctl print "$service" >/dev/null 2>&1; then
    launchctl bootout "$service"
fi
if [ -f "$temporary/rex-hotkey" ]; then
    mv -f "$temporary/rex-hotkey" "$binary"
    printf '%s\n' "$source_hash" > "$checksum"
fi
if ! cmp -s "$temporary/$label.plist" "$plist"; then
    chmod 644 "$temporary/$label.plist"
    mv -f "$temporary/$label.plist" "$plist"
fi

launchctl enable "$service"
if ! launchctl print "$service" >/dev/null 2>&1; then
    launchctl bootstrap "$domain" "$plist"
fi
launchctl print "$service" >/dev/null
printf 'Rex hotkey installed (Option-Command-T).\n'
