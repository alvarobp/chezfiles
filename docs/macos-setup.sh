#!/bin/bash

# macOS Setup Script
# This script installs and configures tools for macOS

# Homebrew
if ! command -v brew &> /dev/null; then
  echo "Installing Homebrew..."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

  # Add Homebrew to PATH for this session
  if [[ "$(uname -m)" == "arm64" ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  else
    eval "$(/usr/local/bin/brew shellenv)"
  fi
else
  echo "Homebrew already installed"
fi

# Update Homebrew
brew update

# Bash Completion (required for bash completion to work)
brew install bash-completion@2

# Terminal Fonts
brew install --cask \
  font-cascadia-mono-nf \
  font-caskaydia-mono-nerd-font

# Terminal Tools
brew install \
  bat \
  eza \
  ripgrep \
  fzf \
  zoxide \
  btop

# Development Tools
brew install \
  git \
  gh \
  neovim \
  mise

# Apps
brew install \
  1password \
  brave-browser \
  chatgpt \
  claude \
  codex \
  docker-desktop \
  google-chrome \
  raycast \
  rectangle \
  rex-app \
  vlc

echo "Setup complete! Please restart your terminal for changes to take effect."
