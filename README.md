# Chezfiles

Dotfiles using chezmoi

Shout-out to https://github.com/typecraft-dev/dotfiles :)

## Requirements

- chezmoi ([https://www.chezmoi.io/install/](https://www.chezmoi.io/install/))

## Install dotfiles

```
chezmoi init --apply https://github.com/alvarobp/chezfiles.git
```

## macOS setup

From the repository root, run `./mac/setup.sh` to install packages and apply macOS preferences.

The [native Rex shortcut](mac/rex-shortcut/README.md) is installed by macOS setup.

See [Raycast over macOS Screen Sharing](mac/raycast-screensharing/README.md) for the optional Screen Sharing utility.

See [USB-triggered monitor input switching](mac/usb-monitor-switch/README.md) to install the optional monitor input switcher on demand.

## Arch Linux setup

See the [Arch installation guide](linux/arch-installation.md). For optional
[Bluetooth and wireless keyboard monitor switching](linux/usb-monitor-switch/README.md),
run `./linux/usb-monitor-switch/install.sh` from the repository root.
