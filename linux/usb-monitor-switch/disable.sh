#!/bin/bash
set -euo pipefail
systemctl --user disable --now usb-monitor-switch.service
