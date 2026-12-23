#!/bin/bash

set -euo pipefail

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
bin_dir="$HOME/.local/bin"
config_dir="$HOME/.config/usb-monitor-switch"
config="$config_dir/config.json"
example="$script_dir/config.example.json"

build_only=false
if [[ $# -eq 1 && "$1" == --build-only ]]; then
  build_only=true
elif [[ $# -ne 0 ]]; then
  echo "Usage: $0 [--build-only]" >&2
  exit 1
fi

if ! xcode-select -p >/dev/null 2>&1 || ! xcrun --find swiftc >/dev/null 2>&1; then
  echo "Installing the Xcode Command Line Tools. Finish installation and run this installer again."
  xcode-select --install
  exit 1
fi

if ! $build_only; then
  if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
    if command -v brew >/dev/null 2>&1; then
      read -r -p "Python 3.8+ is required for configuration. Install via Homebrew? [Y/n] " answer
      case "$answer" in
        ''|y|Y|yes|YES) brew install python ;;
        *) exit 1 ;;
      esac
    fi
    if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
      echo "Python 3.8+ is required. Install it and rerun the installer." >&2
      exit 1
    fi
  fi
fi

mkdir -p "$bin_dir" "$config_dir"
temporary=$(mktemp "$bin_dir/usb-monitor-switch.XXXXXX")
trap 'rm -f "$temporary"' EXIT

swiftc -O "$script_dir"/*.swift -o "$temporary"
chmod 755 "$temporary"
mv -f "$temporary" "$bin_dir/usb-monitor-switch"

printf 'Installed %s\n' "$bin_dir/usb-monitor-switch"

if $build_only; then
  if [ ! -e "$config" ]; then
    cp -n "$example" "$config"
  fi
  printf 'Configuration: %s\n' "$config"
  exit 0
fi

reconfigure=true
if [ -f "$config" ] && "$bin_dir/usb-monitor-switch" --check-config "$config" >/dev/null 2>&1 &&
  python3 -c 'import json, sys; sys.exit(json.load(open(sys.argv[1])) == json.load(open(sys.argv[2])))' "$config" "$example"; then
  read -r -p "Existing configuration found. Reconfigure? [y/N] " answer
  case "$answer" in
    y|Y|yes|YES) ;;
    *) reconfigure=false ;;
  esac
fi
if $reconfigure; then
  python3 "$script_dir/configure.py" "$bin_dir/usb-monitor-switch" "$config" "$example"
else
  printf 'Using existing configuration: %s\n' "$config"
fi

label=local.usb-monitor-switch
domain="gui/$(id -u)"
if launchctl print "$domain/$label" >/dev/null 2>&1; then
  read -r -p "Restart the running monitor switcher to apply these settings? [Y/n] " answer
  case "$answer" in
    ''|y|Y|yes|YES) "$script_dir/enable.sh" ;;
  esac
else
  read -r -p "Enable automatic monitor switching now and at login? [Y/n] " answer
  case "$answer" in
    ''|y|Y|yes|YES) "$script_dir/enable.sh" ;;
    *) printf 'To enable it later, run %s/enable.sh\n' "$script_dir" ;;
  esac
fi
