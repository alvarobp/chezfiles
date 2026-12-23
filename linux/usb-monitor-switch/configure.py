"""Interactive setup for the optional Linux monitor switcher."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from monitor_switch import (DEVICE, GLib, GUdev, bluez, property_value, receiver_ids,
                            receiver_key, validate)

RULE = Path("/etc/udev/rules.d/71-usb-monitor-switch.rules")


def yes(question):
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")


def choose(title, items):
    if not items:
        print(f"No options available for {title}.")
        return None
    print(title)
    for index, (label, _) in enumerate(items, 1):
        print(f"  {index}. {label}")
    while True:
        answer = input("Number (Enter to skip): ").strip()
        if not answer:
            return None
        if answer.isdecimal() and 1 <= int(answer) <= len(items):
            return items[int(answer) - 1][1]


def bluetooth_devices():
    manager = bluez()
    devices = []
    for obj in manager.get_objects():
        device = obj.get_interface(DEVICE)
        if device and property_value(device, "Paired"):
            address = property_value(device, "Address")
            devices.append((f'{property_value(device, "Alias")} ({address})', address))
    return sorted(devices)


def receivers():
    client = GUdev.Client.new(["hidraw"])
    devices = []
    for device in client.query_by_subsystem("hidraw"):
        vendor, product, interface = receiver_ids(device)
        if vendor and product and interface:
            label = f'{vendor}:{product} {device.get_property("ID_MODEL")} interface {interface}'
            devices.append((label, (int(vendor, 16), int(product, 16), int(interface, 16))))
    return sorted(devices)


def configure_monitor():
    output = subprocess.check_output(["ddcutil", "detect", "--terse"], text=True)
    monitors = []
    for line in output.splitlines():
        match = re.match(r"\s*Monitor:\s+([^:]+):([^:]+):(.+)", line)
        if match:
            monitors.append((match[0].strip(), match[3].strip()))
    serial = choose("Select a monitor by serial number", monitors)
    if serial:
        selector = ["--sn", serial]
    else:
        print(output)
        bus = input("I²C bus number (may change across boots): ").strip()
        if not bus.isdecimal():
            sys.exit("A monitor selector is required.")
        selector = ["--bus", bus]
    command = ["/usr/bin/ddcutil", *selector]
    input("Select this computer's input on the monitor, then press Enter to read it. ")
    result = subprocess.run([*command, "getvcp", "60", "--terse"], text=True, stdout=subprocess.PIPE)
    match = re.search(r"^VCP 60 SNC x([0-9a-fA-F]+)$", result.stdout, re.MULTILINE)
    current = int(match[1], 16) & 255 if match and not result.returncode else None
    default = f" [{current}]" if current else ""
    code = input(f"Desired input code in decimal{default}: ").strip() or str(current)
    if not code.isdecimal() or not 1 <= int(code) <= 255:
        sys.exit("Expected a decimal input code in 1..255.")
    return [*command, "setvcp", "60", str(int(code)), "--noverify"]


def configure(example):
    address = choose("Paired Bluetooth device", bluetooth_devices())
    receiver = None
    print("The bundled wireless profile was tested with an Air75 V2 dongle (19f5:3247, interface 01).")
    print("Skip unless your receiver sends the same empty report sequences.")
    ids = choose("Receiver HID interface", receivers())
    if ids:
        receiver = dict(example["receiver"], vendorID=ids[0], productID=ids[1], interface=ids[2])
    if not address and not receiver:
        sys.exit("No triggers selected.")
    config = dict(bluetoothAddress=address, receiver=receiver,
                  onAttach=configure_monitor(), debounceSeconds=1)
    validate(config)
    return config


def access_rule(receiver):
    vendor, product, interface = receiver_key(receiver)
    return (f'SUBSYSTEM=="hidraw", ENV{{ID_VENDOR_ID}}=="{vendor}", '
            f'ENV{{ID_MODEL_ID}}=="{product}", ENV{{ID_USB_INTERFACE_NUM}}=="{interface}", '
            'TAG+="uaccess"\n')


def setup_access(receiver):
    rule = access_rule(receiver)
    if RULE.exists() and RULE.read_text() == rule:
        return
    print(f"Active local users need access to this HID interface. Proposed {RULE}:\n{rule}")
    if not yes("Install or replace that rule with sudo and reload udev?"):
        print("The receiver trigger requires read access to that interface.")
        return
    with tempfile.NamedTemporaryFile(mode="w") as file:
        file.write(rule)
        file.flush()
        subprocess.run(["sudo", "install", "-m644", file.name, RULE], check=True)
    subprocess.run(["sudo", "udevadm", "control", "--reload"], check=True)
    client = GUdev.Client.new(["hidraw"])
    for device in client.query_by_subsystem("hidraw"):
        if receiver_ids(device) == receiver_key(receiver):
            subprocess.run(["sudo", "udevadm", "trigger", "--action=change", "--settle",
                            device.get_sysfs_path()], check=True)


def main(path):
    example = json.loads(Path(__file__).with_name("config.example.json").read_text())
    existing = None
    if path.exists():
        try:
            existing = json.loads(path.read_text())
            validate(existing)
        except ValueError as error:
            print(f"Invalid existing configuration: {error}")
            existing = None
    if existing and existing != example and not yes("Reconfigure the existing settings?"):
        config = existing
    else:
        config = configure(example)
        content = json.dumps(config, indent=2) + "\n"
        print(content)
        if not yes(f"Save to {path}?"):
            sys.exit("Configuration unchanged.")
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
            file.write(content)
        os.replace(file.name, path)
    if config.get("receiver"):
        setup_access(config["receiver"])


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except (OSError, GLib.Error, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
