# Monitor input switching on Arch Linux

Select this computer's video input when a paired Bluetooth device connects or
a wireless keyboard returns to its USB receiver. Each trigger works even if
the other device is already connected. The systemd user service waits for
events. It never switches on startup, USB enumeration or disconnect.

This is the Linux counterpart of the [macOS switcher](../../mac/usb-monitor-switch/README.md).
Both are optional installs outside `chezmoi apply`. Keep the Mac's `onDetach`
null and `switchOnStartup` false. Each computer should claim only its own input.
If you deliberately connect devices to different hosts, the last command wins.

## Install on demand

From the repository root, as your desktop user, run

```bash
./linux/usb-monitor-switch/install.sh
```

Setup reads `/etc/os-release` and currently supports Arch Linux. It offers to
install missing packages with pacman (`python`, `python-gobject`, `libgudev`,
`bluez`, `ddcutil`) and load `i2c-dev` if needed. Enable DDC/CI in your monitor's
menu. For Bluetooth, start `bluetooth.service` and pair the device before setup.

1. Choose a paired Bluetooth device and/or a receiver interface. Enter skips a
   trigger. On the SER8 choose MX Master 4 and `19f5:3247` **interface 01**.
2. Select the monitor by serial number, or use its I²C bus if the serial is
   missing or ambiguous. Bus numbers can change across boots. Select the local
   input on the monitor and confirm the decimal value read from VCP 60.
3. Review and save `~/.config/usb-monitor-switch/config.json`. For the receiver,
   setup offers to install `/etc/udev/rules.d/71-usb-monitor-switch.rules` and
   reload udev with sudo. The rule grants the active local user read/write
   access to matching HID interfaces by vendor, product and interface number.
   This can expose input data. The watcher opens only the selected interface
   read-only. Bluetooth alone requires no HID rule.
4. Decline automatic startup until the checks below pass. Rerun the installer
   to reuse or replace the configuration and enable or restart the service.

`install.sh --build-only` installs the script and copies the
[example configuration](config.example.json) only if the config is absent.
Replace the example address and monitor serial before use. Manual installation
also requires read access to the configured receiver.

## Verify the inactive input first

Run as your regular user. Replace the serial and decimal input code below
with your own. Start the timed command with the Dell on DisplayPort, then use
the monitor menu to select a live Mac input during the first 15 seconds.

```bash
ddcutil detect --terse
serial='YOUR_MONITOR_SERIAL'
ddcutil --sn "$serial" getvcp 60 --terse
(
  sleep 15
  ddcutil --sn "$serial" getvcp 60 --terse
  ddcutil --sn "$serial" setvcp 60 15 --noverify
  sleep 5
  ddcutil --sn "$serial" getvcp 60 --terse
)
```

Confirm the picture returns. On the Beelink SER8 and Dell P2725QE we observed
DisplayPort (`x0f`), USB-C (`x1b`) while DisplayPort was inactive, then
DisplayPort (`x0f`) again. [ddcutil setvcp](https://www.ddcutil.com/command_setvcp/)
can finish before a monitor changes inputs. If the picture does not return,
restore it manually and resolve DDC/CI access before enabling automation.

## Validate and manage the service

With the service stopped, test events without issuing monitor commands.

```bash
config="$HOME/.config/usb-monitor-switch/config.json"
~/.local/bin/usb-monitor-switch --check-config "$config"
~/.local/bin/usb-monitor-switch --dry-run "$config"
```

Switch each device away for a few seconds and back separately. Expect one
`Would run` per return and none for ordinary typing. Stop with Ctrl+C. From
the repository root, enable the service now and at login with

```bash
./linux/usb-monitor-switch/enable.sh
journalctl --user -fu usb-monitor-switch.service
```

After editing the configuration, run `systemctl --user restart usb-monitor-switch.service`.
To stop switching and disable startup, run `./linux/usb-monitor-switch/disable.sh`.
This preserves configuration and permissions. To revoke the optional grant,
remove `/etc/udev/rules.d/71-usb-monitor-switch.rules`, run
`sudo udevadm control --reload` and reconnect the receiver.

## Triggers and limitations

- `bluetoothAddress` selects one paired device by address. The watcher uses
  [BlueZ Device1](https://bluez.readthedocs.io/en/latest/device-api/) on the
  system bus and responds to a change of `Connected` to true. A genuine
  reconnect after sleep can also trigger it.
- `receiver` selects a USB HID interface with decimal `vendorID`, `productID`
  and `interface`. udev tracks node changes, including when the receiver's
  product name changes. Omit either trigger or set it to null to disable it.
- `onAttach` is an argument array starting with an absolute executable.
  The watcher invokes it directly with a ten-second timeout. Connections
  within `debounceSeconds` (default 1) coalesce. A disconnect cancels only
  that device's pending action.

### NuPhy Air75 V2 with the physical wired/wireless switch

The permanently plugged-in dongle (`19f5:3247`, revision 2.09) did not
consistently re-enumerate on wireless changes. We saw no dedicated connection
notification on the vendor interface. Instead, [hidraw](https://docs.kernel.org/hid/hidraw.html)
interface 01 showed a repeatable pattern of numbered reports with zero payloads.

| Physical action | Empty report IDs on interface 01 | Result |
| --- | --- | --- |
| Switch to wired | Six `2` reports, then `1,2,3,4` about 1.8 s later | Ignore the departure reset and wait for return |
| Switch back to 2.4 GHz | `1,2,3,4` | Select the local input once |

The profile stores these sequences in `departureReports` and `resetReports`.
Adjacent reports in a sequence must be within 250 ms. Nonempty reports
break the sequence. Ordinary key presses, idle time and USB presence do
not trigger switching. No key values are recorded.

With `acceptFirstReturn: true`, the first complete reset after a three-second
startup guard can also trigger a switch. This handles starting while wired.
An unrelated identical reset could look like that first return. Set it to
false to require a full observed departure first. The pattern is inferred
from this firmware. Validate other firmware and switching methods in dry-run
mode before relying on them.

Both the physical wireless switch and MX Master 4 Bluetooth reconnection
independently restored DisplayPort from USB-C under a systemd user service.
Run the automated tests from this directory with `/usr/bin/python3 -B -m unittest`.
