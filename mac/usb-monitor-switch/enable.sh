#!/bin/bash

set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
binary="$HOME/.local/bin/usb-monitor-switch"
config="$HOME/.config/usb-monitor-switch/config.json"
label=local.usb-monitor-switch
domain="gui/$(id -u)"
plist="$HOME/Library/LaunchAgents/$label.plist"
log="$HOME/Library/Logs/usb-monitor-switch.log"

if [ ! -x "$binary" ] || [ ! -f "$config" ]; then
  echo "Run install.sh to install and configure the monitor switcher first." >&2
  exit 1
fi
"$binary" --check-config "$config"

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
temporary=$(mktemp "$plist.XXXXXX")
trap 'rm -f "$temporary"' EXIT
cp "$script_dir/$label.plist" "$temporary"
plutil -replace ProgramArguments -array "$temporary"
plutil -insert ProgramArguments.0 -string "$binary" "$temporary"
plutil -insert ProgramArguments.1 -string "$config" "$temporary"
plutil -replace StandardOutPath -string "$log" "$temporary"
plutil -replace StandardErrorPath -string "$log" "$temporary"
plutil -lint "$temporary"
chmod 644 "$temporary"
mv -f "$temporary" "$plist"

if launchctl print "$domain/$label" >/dev/null 2>&1; then
  launchctl bootout "$domain/$label"
fi
launchctl enable "$domain/$label"
launchctl bootstrap "$domain" "$plist"
launchctl print "$domain/$label" >/dev/null
printf 'Monitor switcher enabled. Log: %s\n' "$log"
