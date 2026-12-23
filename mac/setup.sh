#!/bin/bash

# macos_version: 27.3 (last checked)

set -e

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

echo "[1/2] Installing packages..."
"$script_dir/install-packages.sh" || {
  status=$?
  echo "Package installation failed (exit $status). macOS preferences were skipped." >&2
  exit "$status"
}

echo
echo "[2/2] Configuring macOS preferences..."
"$script_dir/preferences.py" || {
  status=$?
  echo "macOS preference setup failed (exit $status)." >&2
  exit "$status"
}

echo "Setup complete! Log out and back in to activate macOS preferences."
