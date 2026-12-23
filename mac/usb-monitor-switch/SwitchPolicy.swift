import Foundation

struct Trigger: Decodable {
    let vendorID: UInt16
    let productID: UInt16
    let serialNumber: String?

    func matches(_ device: USBDevice) -> Bool {
        device.vendorID == Int(vendorID) && device.productID == Int(productID) &&
            (serialNumber == nil || serialNumber == device.serialNumber)
    }
}

struct Configuration: Decodable {
    let triggers: [Trigger]
    let onAttach: [String]?
    let onDetach: [String]?
    let switchOnStartup: Bool?
    let debounceSeconds: Double?

    func validate() throws {
        guard !triggers.isEmpty else {
            throw ConfigurationError.invalid("At least one USB trigger is required")
        }
        guard onAttach != nil || onDetach != nil else {
            throw ConfigurationError.invalid("Configure onAttach, onDetach, or both")
        }
        for command in [onAttach, onDetach].compactMap({ $0 }) {
            guard let executable = command.first, executable.hasPrefix("/") else {
                throw ConfigurationError.invalid("Commands must begin with an absolute executable path")
            }
        }
        let delay = debounceSeconds ?? 1
        guard delay.isFinite, delay >= 0 else {
            throw ConfigurationError.invalid("debounceSeconds must be finite and nonnegative")
        }
    }
}

enum ConfigurationError: Error {
    case invalid(String)
}

struct SwitchPolicy {
    let config: Configuration
    private(set) var presence: Bool?

    mutating func update(devices: [USBDevice]) -> [String]? {
        let present = config.triggers.contains { trigger in
            devices.contains(where: trigger.matches)
        }
        guard presence != present else { return nil }
        let initial = presence == nil
        presence = present
        guard !initial || config.switchOnStartup == true else { return nil }
        return present ? config.onAttach : config.onDetach
    }
}
