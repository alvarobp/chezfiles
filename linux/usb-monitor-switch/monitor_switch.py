#!/usr/bin/python3
"""Watch BlueZ and a USB receiver for independent local attach events."""

import argparse
from collections import deque
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import gi

gi.require_version("GUdev", "1.0")
from gi.repository import Gio, GLib, GLibUnix, GUdev

DEVICE = "org.bluez.Device1"


def validate(config):
    if not isinstance(config, dict) or set(config) - {
        "bluetoothAddress", "receiver", "onAttach", "debounceSeconds"
    }:
        raise ValueError("Expected a Linux switcher configuration with known fields")
    address = config.get("bluetoothAddress")
    receiver = config.get("receiver")
    if address is None and receiver is None:
        raise ValueError("Configure bluetoothAddress, receiver or both")
    if address is not None and not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", str(address)):
        raise ValueError("Invalid Bluetooth address")
    if receiver is not None:
        if not isinstance(receiver, dict):
            raise ValueError("Expected a receiver object")
        for field, limit in (("vendorID", 65535), ("productID", 65535), ("interface", 255)):
            if type(receiver.get(field)) is not int or not 0 <= receiver[field] <= limit:
                raise ValueError(f"Invalid receiver {field}")
        for field in ("departureReports", "resetReports"):
            ids = receiver.get(field)
            if not isinstance(ids, list) or not ids or not all(type(i) is int and 1 <= i <= 255 for i in ids):
                raise ValueError(f"Invalid receiver {field}")
        if type(receiver.get("acceptFirstReturn", False)) is not bool:
            raise ValueError("acceptFirstReturn must be a boolean")
    command = config.get("onAttach")
    if not (isinstance(command, list) and command and
            all(isinstance(s, str) and "\0" not in s for s in command) and os.path.isabs(command[0])):
        raise ValueError("onAttach must be an argument array starting with an absolute executable")
    delay = config.get("debounceSeconds", 1)
    if type(delay) not in (int, float) or not 0 <= delay <= 3600:
        raise ValueError("debounceSeconds must be between 0 and 3600")


class ReceiverState:
    """Recognize bursts of empty numbered HID reports. Never retain their payloads."""

    def __init__(self, receiver, now):
        self.departure = tuple(receiver["departureReports"])
        self.reset = tuple(receiver["resetReports"])
        self.ids = deque(maxlen=max(len(self.departure), len(self.reset)))
        self.last = now
        self.ready = now + 3  # Ignore enumeration and a departure already in progress.
        self.leaving = False
        self.armed = receiver.get("acceptFirstReturn", False)

    def report(self, data, now):
        if now - self.last > 0.25:
            self.ids.clear()
        self.last = now
        if len(data) < 2 or any(data[1:]):
            self.ids.clear()
            return None
        self.ids.append(data[0])
        ids = tuple(self.ids)
        if ids[-len(self.departure):] == self.departure:
            self.ids.clear()
            self.leaving = True
            return False
        if ids[-len(self.reset):] != self.reset:
            return None
        self.ids.clear()
        # The same reset occurs in both directions. The first after the
        # departure marker belongs to the wired transition.
        if self.leaving:
            self.leaving = False
            self.armed = True
        elif self.armed and now >= self.ready:
            self.armed = False
            return True
        return None


class Switch:
    def __init__(self, config, dry_run):
        self.command = config["onAttach"]
        self.delay = round(1000 * config.get("debounceSeconds", 1))
        self.dry_run = dry_run
        self.pending = set()
        self.timer = None

    def change(self, source, attached):
        print(source, "connected" if attached else "disconnected", flush=True)
        if not attached:
            self.pending.discard(source)
            return
        self.pending.add(source)
        if self.timer is not None:
            GLib.source_remove(self.timer)
        self.timer = GLib.timeout_add(self.delay, self.run)

    def run(self):
        self.timer = None
        if not self.pending:
            return GLib.SOURCE_REMOVE
        self.pending.clear()
        print("Would run" if self.dry_run else "Running", self.command, flush=True)
        if not self.dry_run:
            try:
                subprocess.run(self.command, check=True, timeout=10)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"Monitor command failed: {error}", file=sys.stderr)
        return GLib.SOURCE_REMOVE


def bluez():
    return Gio.DBusObjectManagerClient.new_for_bus_sync(
        Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.DO_NOT_AUTO_START,
        "org.bluez", "/", None, None, None
    )


def property_value(proxy, name):
    value = proxy.get_cached_property(name)
    return value.unpack() if value is not None else None


def watch_bluetooth(manager, address, switch):
    connected = False

    def matches(proxy):
        return (proxy.get_interface_name() == DEVICE and
                property_value(proxy, "Address") == address.upper())

    def changed(manager, obj, proxy, properties, invalidated):
        nonlocal connected
        if not matches(proxy):
            return
        value = properties.unpack().get("Connected")
        if value is not None and value != connected:
            connected = value
            switch.change("Bluetooth", value)

    def baseline(manager, obj):
        nonlocal connected
        proxy = obj.get_interface(DEVICE)
        if proxy and matches(proxy):
            connected = bool(property_value(proxy, "Connected"))

    def removed(manager, obj):
        nonlocal connected
        proxy = obj.get_interface(DEVICE)
        if proxy and matches(proxy) and connected:
            connected = False
            switch.change("Bluetooth", False)

    for obj in manager.get_objects():
        baseline(manager, obj)
    manager.connect("object-added", baseline)
    manager.connect("object-removed", removed)
    manager.connect("interface-proxy-properties-changed", changed)


def receiver_ids(device):
    fields = ("ID_VENDOR_ID", "ID_MODEL_ID", "ID_USB_INTERFACE_NUM")
    return tuple(device.get_property(k) for k in fields)


def receiver_key(receiver):
    return (f'{receiver["vendorID"]:04x}', f'{receiver["productID"]:04x}',
            f'{receiver["interface"]:02x}')


def watch_receiver(client, receiver, switch):
    key = receiver_key(receiver)
    readers = {}

    def close(path):
        fd, source = readers.pop(path)
        GLib.source_remove(source)
        os.close(fd)
        switch.change("Receiver", False)

    def event(client, action, device):
        path = device.get_device_file()
        if action == "remove" and path in readers:
            close(path)
        if action not in ("add", "change") or path in readers or receiver_ids(device) != key:
            return
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except OSError as error:
            print(f"Receiver unavailable: {error}", file=sys.stderr)
            return
        state = ReceiverState(receiver, time.monotonic())

        def read(fd, condition):
            try:
                data = os.read(fd, 4096)
            except BlockingIOError:
                return GLib.SOURCE_CONTINUE
            except OSError:
                data = b""
            if not data:
                close(path)
                return GLib.SOURCE_REMOVE
            attached = state.report(data, time.monotonic())
            if attached is not None:
                switch.change("Receiver", attached)
            return GLib.SOURCE_CONTINUE

        source = GLibUnix.fd_add_full(GLib.PRIORITY_DEFAULT, fd,
                                      GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, read)
        readers[path] = fd, source
        print("Watching receiver", path, flush=True)

    client.connect("uevent", event)
    for device in client.query_by_subsystem("hidraw"):
        event(client, "add", device)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-config", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text())
        validate(config)
    except (ValueError, OSError) as error:
        sys.exit(f"Invalid configuration: {error}")
    if args.check_config:
        return
    switch = Switch(config, args.dry_run)
    if config.get("bluetoothAddress"):
        manager = bluez()
        watch_bluetooth(manager, config["bluetoothAddress"], switch)
        print("Watching BlueZ", flush=True)
    if config.get("receiver"):
        client = GUdev.Client.new(["hidraw"])
        watch_receiver(client, config["receiver"], switch)
    try:
        GLib.MainLoop().run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
