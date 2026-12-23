#!/bin/bash

# macos_version: 27.3 (last checked)

set -e

script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

"$script_dir/install-packages.sh"

echo "Configuring macOS preferences..."
"$script_dir/preferences.py"

echo "Setup complete! Log out and back in to activate macOS preferences."
