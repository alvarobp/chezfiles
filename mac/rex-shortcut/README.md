# Native Rex shortcut

Option-Command-T opens Rex or activates its existing window, even when Brave or Finder is in the foreground. A small Swift process registers the shortcut exclusively using macOS Carbon's `RegisterEventHotKey` API. It uses AppKit to open Rex and needs no Accessibility or Input Monitoring access.

## Install or update

The shortcut is installed by `mac/setup.sh`. To install or update just the shortcut, run from the repository root:

```sh
./mac/rex-shortcut/install.sh
```

The installer requires Apple's Swift compiler (Xcode Command Line Tools). Rex must be installed for the shortcut to open it. It removes the former Automator Quick Action and its Services shortcut, compiles the helper only when necessary, and loads `local.rex-hotkey` into the current GUI login session. The LaunchAgent starts automatically at future logins.

## Check the shortcut

Press Option-Command-T with Brave or Finder active. Rex should come to the foreground. To check the agent or view recent shortcut events:

```sh
launchctl print "gui/$(id -u)/local.rex-hotkey"
log show --last 5m --info --predicate 'subsystem == "local.rex-hotkey"'
```

## Uninstall

```sh
./mac/rex-shortcut/uninstall.sh
```

This unloads the agent and removes its plist and compiled helper. The old Automator shortcut remains removed. Running the installer or `mac/setup.sh` again reinstalls the native shortcut.
