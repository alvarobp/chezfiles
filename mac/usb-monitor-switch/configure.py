#!/usr/bin/env python3
"""Interactive installer configuration. Used only during setup."""

import json
import math
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def yes(prompt, default=False):
    while True:
        answer = input(f"{prompt} [{'Y/n' if default else 'y/N'}] ").strip().lower()
        if not answer:
            return default
        if answer in ("y", "yes", "n", "no"):
            return answer.startswith("y")
        print("Enter y or n.")


def choose(prompt, options, multiple=False, default=None):
    for index, option in enumerate(options, 1):
        print(f"  {index}. {option}")
    while True:
        suffix = f" [{default}]" if default is not None else ""
        answer = input(f"{prompt}{suffix}: ").strip()
        if not answer and default is not None:
            answer = str(default)
        try:
            selections = list(dict.fromkeys(int(item) - 1 for item in answer.split(",")))
            if all(0 <= index < len(options) for index in selections) and (multiple or len(selections) == 1):
                return selections if multiple else selections[0]
        except ValueError:
            pass
        print("Choose a listed number" + (" or comma-separated numbers." if multiple else "."))


def usb_devices(binary):
    output = subprocess.check_output([binary, "--list-usb"], text=True, timeout=10)
    devices = json.loads(output)
    return {
        (device["vendorID"], device["productID"], device.get("serialNumber") or ""): device
        for device in devices
    }


def detect_switched_devices(binary, connected):
    print("Switch the USB devices away (or unplug them), wait 3 seconds, then reconnect.", flush=True)
    print("Watching for up to 60 seconds. No keypress needed while disconnected.", flush=True)
    missing = set()
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        current = usb_devices(binary)
        missing.update(connected.keys() - current.keys())
        if missing & current.keys():
            time.sleep(1)  # Allow the rest of the hub's devices to enumerate.
            current = usb_devices(binary)
            candidates = missing & current.keys()
            if candidates:
                return [current[key] for key in sorted(candidates)]
        time.sleep(0.5)
    print("No disconnect/reconnect cycle detected. Showing currently connected devices.")
    return []


def describe_device(device):
    name = device.get("name") or "USB device"
    vendor = device.get("vendorName")
    if vendor:
        name = f"{name} — {vendor}"
    label = f"{name} ({device['vendorID']:04x}:{device['productID']:04x})"
    if device.get("serialNumber"):
        label += f" serial {device['serialNumber']}"
    return label


def select_triggers(binary, existing):
    if existing:
        connected = usb_devices(binary)
        print("Current USB triggers:")
        for trigger in existing:
            matches = [device for device in connected.values()
                       if device["vendorID"] == trigger["vendorID"] and device["productID"] == trigger["productID"]
                       and (not trigger.get("serialNumber") or device.get("serialNumber") == trigger["serialNumber"])]
            print(f"  {describe_device(matches[0] if matches else trigger)}")
        if yes("Keep these triggers?", True):
            return existing
    while True:
        input("Connect the USB device(s) to this Mac, then press Enter. ")
        connected = usb_devices(binary)
        candidates = []
        if connected and yes("Detect which devices follow the USB switch?", True):
            candidates = detect_switched_devices(binary, connected)
        if candidates:
            print("Detected devices that disconnected and reconnected:")
            if not yes("Choose from these devices?", True):
                candidates = []
        if not candidates:
            candidates = sorted(usb_devices(binary).values(), key=describe_device)
            print("Connected USB devices:")
        if not candidates:
            print("No USB devices found. Connect a device and try again.")
            continue
        selected = choose("Select trigger(s), comma-separated", [describe_device(d) for d in candidates], True, 1 if len(candidates) == 1 else None)
        return [
            {key: device[key] for key in ("vendorID", "productID", "serialNumber") if device.get(key) is not None}
            for device in (candidates[index] for index in selected)
        ]


def run_query(command):
    try:
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15)
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def m1ddc_displays(executable):
    # The direct DDC scan can see monitors displaying another computer. Prefer
    # unique EDID serials, which remain usable when macOS loses the display.
    output = run_query([executable, "display", "list", "all"])
    entries = re.findall(r"^\[\d+\]\s+(.+)\s+\(([^()]+)\)(?:\s+- no matching macOS display)?\s*$", output or "", re.MULTILINE)
    choices = [(name, f"serial={serial}") for name, serial in entries
               if serial not in ("-", "(null)", "null") and sum(other == serial for _, other in entries) == 1
               and not re.fullmatch(r"[0-9a-fA-F-]{36}", serial)]
    if choices:
        return choices

    output = run_query([executable, "display", "list"])
    entries = re.findall(r"^\[\d+\]\s+(.+)\s+\(([0-9a-fA-F-]{36})\)\s*$", output or "", re.MULTILINE)
    return [(name, uuid) for name, uuid in entries]


def configure_m1ddc(executable):
    displays = m1ddc_displays(executable)
    if not displays:
        print("m1ddc found no selectable monitor. Check the connection and DDC/CI, or choose another backend.")
        return None
    selected = choose("Select monitor", [f"{name} ({identifier})" for name, identifier in displays], default=1 if len(displays) == 1 else None)
    prefix = [executable, "display", displays[selected][1]]
    control = ("input", "input-alt")[choose("Select input control", ["Standard input", "Alternate input control"], default=1)]
    print("Select the desired video input on the monitor itself before reading its current input code.")
    if yes("Read current input code from the monitor?", True):
        current = run_query(prefix + ["get", control])
        if current is None or not current.isdecimal():
            print("The monitor did not return an input code. Enter a known code manually.")
            current = None
        else:
            print(f"Monitor reports input code {current}.")
            if control == "input" and int(current) > 255:
                # Standard DDC input selection is a one-byte VCP value. Some
                # monitors return the input code in both bytes of the readback.
                current = str(int(current) & 0xff)
                print(f"Standard input uses the low byte. Suggested input code: {current}.")
    else:
        current = None
    while True:
        value = input(f"Desired input code{' [' + current + ']' if current else ''}: ").strip() or current
        if value and value.isdecimal() and 0 <= int(value) <= 65535:
            return prefix + ["set", control, str(int(value))]
        print("Enter a decimal input code reported by your monitor or backend.")


def custom_command():
    while True:
        line = input("Enter the executable and arguments (quote paths with spaces): ").strip()
        try:
            command = shlex.split(line)
            executable = shutil.which(os.path.expanduser(command[0])) if command else None
            if executable:
                return [os.path.abspath(executable), *command[1:]]
        except ValueError as error:
            print(error)
        print("Executable not found. Enter an installed executable or script.")


def configure_action(label, existing, default_enabled):
    print(f"\n{label}")
    if existing:
        print(f"Current command: {shlex.join(existing)}")
        if (Path(existing[0]).name == "m1ddc" and existing[-3:-1] == ["set", "input"]
                and existing[-1].isdecimal() and int(existing[-1]) > 255):
            code = int(existing[-1]) & 0xff
            if yes(f"Standard input is a one-byte value. Use input code {code} instead?", True):
                existing = [*existing[:-1], str(code)]
        if shutil.which(existing[0]) and yes("Keep this command?", True):
            return existing
        if not shutil.which(existing[0]):
            print("The saved executable is missing or is not executable.")
    elif not yes("Configure an action?", default_enabled):
        return None

    while True:
        executable = shutil.which("m1ddc")
        brew = shutil.which("brew")
        options = ["Custom executable or script", "Disable this action"]
        if executable or (platform.machine() == "arm64" and brew):
            options.insert(0, "m1ddc" if executable else "m1ddc (install with Homebrew)")
        elif platform.machine() == "arm64":
            print("Install Homebrew from https://brew.sh/ to enable automatic m1ddc installation.")
        selection = options[choose("Monitor backend", options, default=1)]
        if selection == "Disable this action":
            return None
        if selection.startswith("m1ddc"):
            if not executable:
                if not yes("Install m1ddc with Homebrew?", True):
                    continue
                if subprocess.run([brew, "install", "m1ddc"]).returncode != 0:
                    print("Installation failed. Choose another backend or retry.")
                    continue
                executable = shutil.which("m1ddc")
                if not executable:
                    print("m1ddc is not on PATH. Add the Homebrew bin directory or enter its full path.")
                    continue
            command = configure_m1ddc(os.path.abspath(executable))
            if command is None:
                continue
        else:
            command = custom_command()
        print(f"Command: {shlex.join(command)}")
        if yes("Execute this command now to test monitor control?"):
            try:
                result = subprocess.run(command, timeout=15)
                if result.returncode != 0:
                    print(f"Command failed (exit {result.returncode}).")
                    if not yes("Keep this command anyway?"):
                        continue
            except (OSError, subprocess.TimeoutExpired) as error:
                print(f"Command failed: {error}")
                if not yes("Keep this command anyway?"):
                    continue
        return command


def configure(binary, path, example):
    config = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text())
            if existing != json.loads(example.read_text()):
                subprocess.run([binary, "--check-config", str(path)], check=True)
                config = existing
        except (ValueError, subprocess.CalledProcessError):
            if not yes(f"The existing configuration at {path} is invalid. Replace it?"):
                return False

    config["triggers"] = select_triggers(binary, config.get("triggers"))
    first_setup = "onAttach" not in config and "onDetach" not in config
    while True:
        config["onAttach"] = configure_action("When USB devices attach", config.get("onAttach"), first_setup)
        config["onDetach"] = configure_action("When USB devices detach", config.get("onDetach"), False)
        if config["onAttach"] or config["onDetach"]:
            break
        print("At least one switching action is required.")
    config["switchOnStartup"] = yes("Switch to the configured input when starting the watcher?", config.get("switchOnStartup") or False)
    while True:
        current = config.get("debounceSeconds")
        if current is None:
            current = 1
        try:
            value = float(input(f"USB debounce delay in seconds [{current}]: ").strip() or current)
            if math.isfinite(value) and value >= 0:
                config["debounceSeconds"] = value
                break
        except ValueError:
            pass
        print("Enter a nonnegative number.")

    content = json.dumps(config, indent=2) + "\n"
    print(f"\nProposed configuration:\n{content}")
    if not yes(f"Save to {path}?", True):
        return False
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temporary:
        temporary.write(content)
    try:
        subprocess.run([binary, "--check-config", temporary.name], check=True)
        os.replace(temporary.name, path)
    finally:
        if os.path.exists(temporary.name):
            os.unlink(temporary.name)
    print(f"Saved {path}")
    return True


if __name__ == "__main__":
    try:
        if not configure(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])):
            print("Configuration cancelled.")
            sys.exit(2)
    except (KeyboardInterrupt, EOFError):
        print("\nConfiguration cancelled.")
        sys.exit(2)
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Configuration failed: {error}", file=sys.stderr)
        sys.exit(1)
