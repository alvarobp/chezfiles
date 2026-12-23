#!/bin/bash

set -euo pipefail

label=local.rex-hotkey
service="gui/$(id -u)/$label"
if launchctl print "$service" >/dev/null 2>&1; then
    launchctl bootout "$service"
fi
rm -f "$HOME/Library/LaunchAgents/$label.plist" \
    "$HOME/.local/share/rex-hotkey/rex-hotkey" \
    "$HOME/.local/share/rex-hotkey/source.sha256"
if [ -d "$HOME/.local/share/rex-hotkey" ]; then
    rmdir "$HOME/.local/share/rex-hotkey"
fi
printf 'Rex hotkey uninstalled.\n'
