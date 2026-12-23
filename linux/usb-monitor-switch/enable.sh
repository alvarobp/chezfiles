#!/bin/bash
set -euo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
binary="$HOME/.local/bin/usb-monitor-switch"
config="$HOME/.config/usb-monitor-switch/config.json"
unit=usb-monitor-switch.service

"$binary" --check-config "$config"
install -Dm644 "$here/$unit" "$HOME/.config/systemd/user/$unit"
systemctl --user daemon-reload
systemctl --user enable "$unit"
systemctl --user restart "$unit"
