# macOS maintenance

- After verifying changes, update the `macos_version` comment in `setup.sh` using `sw_vers -productVersion`. Keep it informational.
- Keep setup self-contained, independent of migration archives, backups and machine-specific UUIDs.
- Merge preferences with existing values and keep repeated runs safe.
- Keep `mac/` in `.chezmoiignore`.

## Index

- [Setup entry point](setup.sh)
- [Packages](install-packages.sh)
- [System preferences](preferences.py)
- [Rex shortcut](rex-shortcut/)
- [Optional Raycast Screen Sharing utility](raycast-screensharing/README.md)
- [Optional USB-triggered monitor input switching](usb-monitor-switch/README.md)
