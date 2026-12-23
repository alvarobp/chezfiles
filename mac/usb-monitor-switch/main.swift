import Foundation

func log(_ message: String) {
    print("\(ISO8601DateFormatter().string(from: Date())) \(message)")
    fflush(stdout)
}

func fail(_ message: String) -> Never {
    fputs("\(message)\n", stderr)
    exit(1)
}

let usage = "Usage: usb-monitor-switch --list-usb | [--dry-run | --check-config] <config.json>"
let arguments = Array(CommandLine.arguments.dropFirst())

if arguments == ["--help"] {
    print(usage)
    exit(0)
}

if arguments == ["--list-usb"] {
    do {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        print(String(decoding: try encoder.encode(USBEvents.devices()), as: UTF8.self))
        exit(0)
    } catch {
        fail("Unable to list USB devices: \(error)")
    }
}

let dryRun = arguments.first == "--dry-run"
let checkConfig = arguments.first == "--check-config"
let paths = dryRun || checkConfig ? Array(arguments.dropFirst()) : arguments
guard paths.count == 1, !paths[0].hasPrefix("--") else { fail(usage) }

let config: Configuration
do {
    config = try JSONDecoder().decode(Configuration.self, from: Data(contentsOf: URL(fileURLWithPath: paths[0])))
    try config.validate()
} catch {
    fail("Invalid configuration: \(error)")
}

if checkConfig { exit(0) }

var policy = SwitchPolicy(config: config)
let monitor = MonitorControl(dryRun: dryRun)
var timer: Timer?

func evaluate() {
    do {
        let previous = policy.presence
        let command = policy.update(devices: try USBEvents.devices())
        if previous != policy.presence {
            log("Trigger \(policy.presence == true ? "present" : "absent")")
        }
        if let command { monitor.run(command) }
    } catch {
        fail("Unable to inspect USB devices: \(error)")
    }
}

// A hub may enumerate several USB devices at once. Evaluate the settled
// registry once instead of switching on individual notifications.
let events = USBEvents {
    timer?.invalidate()
    timer = Timer.scheduledTimer(withTimeInterval: config.debounceSeconds ?? 1, repeats: false) { _ in
        evaluate()
    }
}

do {
    try events.start()
} catch {
    fail("Unable to subscribe to USB events: \(error)")
}

log("Watching USB events\(dryRun ? " (dry run)" : "")")
evaluate()
withExtendedLifetime(events) { CFRunLoopRun() }
