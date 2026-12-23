#!/bin/bash

set -euo pipefail

label=local.usb-monitor-switch
domain="gui/$(id -u)"

launchctl disable "$domain/$label"
if launchctl print "$domain/$label" >/dev/null 2>&1; then
  launchctl bootout "$domain/$label"
fi
printf 'Monitor switcher disabled. Run enable.sh to start it again.\n'
