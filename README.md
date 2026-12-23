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

See [Raycast over macOS Screen Sharing](mac/raycast-screensharing/README.md) for the optional Screen Sharing utility.

See [USB-triggered monitor input switching](mac/usb-monitor-switch/README.md) to install the optional monitor input switcher on demand.
