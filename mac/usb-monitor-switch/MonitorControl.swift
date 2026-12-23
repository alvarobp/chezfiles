import Foundation

struct MonitorControl {
    let dryRun: Bool
    private let queue = DispatchQueue(label: "monitor-control")

    func run(_ command: [String]) {
        queue.async { execute(command) }
    }

    private func execute(_ command: [String]) {
        log("\(dryRun ? "Would run" : "Running"): \(command)")
        guard !dryRun else { return }

        let process = Process()
        process.executableURL = URL(fileURLWithPath: command[0])
        process.arguments = Array(command.dropFirst())
        do {
            try process.run()
            process.waitUntilExit()
            if process.terminationStatus != 0 {
                log("Monitor command failed (\(process.terminationReason), status \(process.terminationStatus))")
            }
        } catch {
            log("Unable to run monitor command: \(error)")
        }
    }
}
