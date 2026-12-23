import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from monitor_switch import DEVICE, GLib, ReceiverState, Switch, validate, watch_bluetooth


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(Path(__file__).with_name("config.example.json").read_text())
        self.state = ReceiverState(self.config["receiver"], 0)

    def reports(self, start, *ids):
        lengths = {1: 16, 2: 6, 3: 3, 4: 3}
        events = []
        for n, report in enumerate(ids):
            data = bytes([report]) + bytes(lengths[report] - 1)
            change = self.state.report(data, start + n * 0.02)
            if change is not None:
                events.append(change)
        return events

    def test_physical_switch(self):
        for start in (10, 40):
            self.assertEqual(self.reports(start, 2, 2, 2, 2, 2, 2), [False])
            self.assertEqual(self.reports(start + 1.8, 1, 2, 3, 4), [])
            self.assertEqual(self.reports(start + 12, 1, 2, 3, 4), [True])
            self.assertEqual(self.reports(start + 14, 1, 2, 3, 4), [])

    def test_start_wired(self):
        self.assertEqual(self.reports(1, 1, 2, 3, 4), [])
        self.assertEqual(self.reports(30, 1, 2, 3, 4), [True])
        self.state = ReceiverState(dict(self.config["receiver"], acceptFirstReturn=False), 0)
        self.assertEqual(self.reports(30, 1, 2, 3, 4), [])

    def test_ignore_unrelated_activity(self):
        self.assertEqual(self.reports(10, 1, 2), [])
        self.assertEqual(self.reports(11, 3, 4), [])
        self.assertEqual(self.reports(12, 1, 2), [])
        self.assertIsNone(self.state.report(bytes([3, 0, 1]), 12.05))
        self.assertEqual(self.reports(12.1, 4), [])

    def test_bluetooth_only_on_matching_rising_edge(self):
        manager, obj, proxy, switch = Mock(), Mock(), Mock(), Mock()
        manager.get_objects.return_value = [obj]
        obj.get_interface.return_value = proxy
        proxy.get_interface_name.return_value = DEVICE
        address = self.config["bluetoothAddress"]
        properties = {"Address": GLib.Variant("s", address), "Connected": GLib.Variant("b", True)}
        proxy.get_cached_property.side_effect = properties.get
        events = {}
        manager.connect.side_effect = lambda name, callback: events.update({name: callback})
        watch_bluetooth(manager, address, switch)

        def update(key, value):
            change = GLib.Variant("a{sb}", {key: value})
            events["interface-proxy-properties-changed"](manager, obj, proxy, change, [])

        update("Connected", True)
        update("ServicesResolved", True)
        properties["Address"] = GLib.Variant("s", "00:11:22:33:44:55")
        update("Connected", False)
        switch.change.assert_not_called()
        properties["Address"] = GLib.Variant("s", address)
        update("Connected", False)
        update("Connected", True)
        update("Connected", True)
        self.assertEqual(switch.change.call_count, 2)
        switch.change.assert_called_with("Bluetooth", True)

    @patch("monitor_switch.subprocess.run")
    def test_pending_sources_are_independent(self, run):
        self.config["debounceSeconds"] = 0
        switch = Switch(self.config, False)
        for source in ("Bluetooth", "Receiver"):
            switch.change(source, True)
        switch.change("Bluetooth", False)
        GLib.MainContext.default().iteration(False)
        run.assert_called_once_with(self.config["onAttach"], check=True, timeout=10)
        switch.change("Bluetooth", True)
        switch.change("Bluetooth", False)
        GLib.MainContext.default().iteration(False)
        self.assertEqual(run.call_count, 1)

    @patch("monitor_switch.subprocess.run")
    def test_dry_run(self, run):
        switch = Switch(self.config, True)
        switch.pending.add("Receiver")
        switch.run()
        run.assert_not_called()

    def test_validate(self):
        validate(self.config)
        validate(dict(self.config, receiver=None))
        validate(dict(self.config, bluetoothAddress=None))
        for changes in (dict(receiver=None, bluetoothAddress=None), dict(onAttach=["relative"]),
                        dict(debounceSeconds=-1), dict(bluetoothAddress="bad"),
                        dict(receiver=dict(self.config["receiver"], interface=-1))):
            with self.assertRaises(ValueError):
                validate(dict(self.config, **changes))


if __name__ == "__main__":
    unittest.main()
