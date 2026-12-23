# Raycast over macOS Screen Sharing

When Apple's Screen Sharing app is active, Option+Space opens Raycast on the
remote Mac. Outside Screen Sharing, the local shortcut behaves normally.

Install this utility on the **local Mac** (the Screen Sharing client). Raycast
should already be configured to use Option+Space on the remote Mac.

## Install

If the Xcode Command Line Tools are missing, install them with
`xcode-select --install` and wait for installation to finish.

From the root of this repository, copy and build the
[Swift source](remote-raycast.swift):

```bash
(
  set -e
  mkdir -p "$HOME/.local/bin"

  src=mac/raycast-screensharing/remote-raycast.swift
  installed="$HOME/.local/bin/remote-raycast.swift"
  binary="$HOME/.local/bin/remote-raycast"

  if ! cmp -s "$src" "$installed" || [ ! -x "$binary" ] || [ "$installed" -nt "$binary" ]; then
    temporary=$(mktemp "$binary.XXXXXX")
    trap 'rm -f "$temporary"' EXIT
    swiftc "$src" -o "$temporary"
    mv -f "$temporary" "$binary"
    cp -p "$src" "$installed"
  fi
)
```

This preserves an up-to-date executable and its existing macOS privacy
permissions.

## Run automatically at login

Install the [LaunchAgent](com.alvarobp.remote-raycast.plist), replacing its
path placeholders with your home directory:

```bash
(
  set -e
  mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

  label=com.alvarobp.remote-raycast
  plist="$HOME/Library/LaunchAgents/$label.plist"
  temporary=$(mktemp "$plist.XXXXXX")
  trap 'rm -f "$temporary"' EXIT

  cp "mac/raycast-screensharing/$label.plist" "$temporary"
  plutil -replace ProgramArguments -array "$temporary"
  plutil -insert ProgramArguments.0 -string "$HOME/.local/bin/remote-raycast" "$temporary"
  plutil -replace StandardOutPath -string "$HOME/Library/Logs/remote-raycast.log" "$temporary"
  plutil -replace StandardErrorPath -string "$HOME/Library/Logs/remote-raycast.log" "$temporary"
  plutil -lint "$temporary"
  chmod 644 "$temporary"
  mv -f "$temporary" "$plist"

  domain="gui/$(id -u)"
  if launchctl print "$domain/$label" >/dev/null 2>&1; then
    launchctl bootout "$domain/$label"
  fi
  launchctl bootstrap "$domain" "$plist"
)
```

## Grant permission

Add `~/.local/bin/remote-raycast` in System Settings → Privacy & Security:

- macOS 26 and earlier: Accessibility
- macOS 27.0–27.2: Device Control and Data Access
- macOS 27.3: System & App Protection Override

After granting permission, restart the service:

```bash
launchctl kickstart -k gui/$(id -u)/com.alvarobp.remote-raycast
```

Test Option+Space with and without Screen Sharing active. The service logs to
`~/Library/Logs/remote-raycast.log`.
