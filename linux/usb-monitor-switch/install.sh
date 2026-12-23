#!/bin/bash
set -euo pipefail

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
binary="$HOME/.local/bin/usb-monitor-switch"
config="$HOME/.config/usb-monitor-switch/config.json"

if [[ $EUID == 0 ]]; then
  echo "Run as your desktop user. Setup will ask before using sudo." >&2
  exit 1
fi
if [[ $# -gt 1 || ( $# == 1 && $1 != --build-only ) ]]; then
  echo "Usage: $0 [--build-only]" >&2
  exit 1
fi

confirm() {
  local answer
  read -r -p "$1 [y/N] " answer
  [[ ${answer,,} == y || ${answer,,} == yes ]]
}

packages=(python python-gobject libgudev ddcutil bluez)
if [[ -r /etc/os-release ]]; then
  . /etc/os-release
fi
if [[ ${ID:-} != arch ]]; then
  echo "Unsupported distribution: ${PRETTY_NAME:-unknown}. Setup currently supports Arch Linux." >&2
  echo "Required Arch packages: ${packages[*]}" >&2
  exit 1
fi
missing=()
for package in "${packages[@]}"; do
  if ! pacman -Qq "$package" >/dev/null 2>&1; then
    missing+=("$package")
  fi
done
if (( ${#missing[@]} )); then
  confirm "Install missing packages with pacman (${missing[*]})?" || exit 1
  sudo pacman -S --needed "${missing[@]}"
fi

install -Dm755 "$here/monitor_switch.py" "$binary"
mkdir -p "$(dirname "$config")"
if [[ ${1:-} == --build-only ]]; then
  if [[ ! -e $config ]]; then
    install -m600 "$here/config.example.json" "$config"
  fi
  echo "Installed $binary. Edit $config before enabling."
  exit 0
fi
if [[ ! -d /sys/class/i2c-dev ]] && confirm "Load i2c-dev now for ddcutil?"; then
  sudo modprobe i2c-dev
fi
/usr/bin/python3 -B "$here/configure.py" "$config"
"$binary" --check-config "$config"
if confirm "Enable or restart automatic switching now and at login?"; then
  "$here/enable.sh"
else
  echo "To enable later, run $here/enable.sh"
fi
