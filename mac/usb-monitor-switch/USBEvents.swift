import Foundation
import IOKit

struct USBDevice: Encodable {
    let vendorID: Int
    let productID: Int
    let serialNumber: String?
    let name: String?
    let vendorName: String?
}

enum USBEventsError: Error {
    case matchingServices(kern_return_t)
    case notificationPort
    case notificationRegistration(kern_return_t)
}

final class USBEvents {
    private var port: IONotificationPortRef?
    private var iterators: [io_iterator_t] = []
    private let onChange: () -> Void

    init(onChange: @escaping () -> Void) {
        self.onChange = onChange
    }

    static func devices() throws -> [USBDevice] {
        var iterator: io_iterator_t = 0
        let result = IOServiceGetMatchingServices(
            kIOMainPortDefault, IOServiceMatching("IOUSBHostDevice"), &iterator
        )
        guard result == KERN_SUCCESS else {
            throw USBEventsError.matchingServices(result)
        }
        defer { IOObjectRelease(iterator) }

        var devices: [USBDevice] = []
        while case let service = IOIteratorNext(iterator), service != 0 {
            defer { IOObjectRelease(service) }
            func property(_ key: String) -> Any? {
                IORegistryEntryCreateCFProperty(service, key as CFString, kCFAllocatorDefault, 0)?
                    .takeRetainedValue()
            }
            guard let vendor = property("idVendor") as? Int,
                  let product = property("idProduct") as? Int else { continue }
            devices.append(USBDevice(
                vendorID: vendor, productID: product,
                serialNumber: property("USB Serial Number") as? String,
                name: property("USB Product Name") as? String,
                vendorName: property("USB Vendor Name") as? String
            ))
        }
        return devices
    }

    func start() throws {
        guard let port = IONotificationPortCreate(kIOMainPortDefault) else {
            throw USBEventsError.notificationPort
        }
        self.port = port
        let source = IONotificationPortGetRunLoopSource(port).takeUnretainedValue()
        CFRunLoopAddSource(CFRunLoopGetCurrent(), source, .defaultMode)

        for notification in [kIOFirstMatchNotification, kIOTerminatedNotification] {
            var iterator: io_iterator_t = 0
            let result = IOServiceAddMatchingNotification(
                port, notification, IOServiceMatching("IOUSBHostDevice"),
                { context, iterator in
                    USBEvents.drain(iterator)
                    guard let context else { return }
                    Unmanaged<USBEvents>.fromOpaque(context).takeUnretainedValue().onChange()
                }, Unmanaged.passUnretained(self).toOpaque(), &iterator
            )
            guard result == KERN_SUCCESS else {
                throw USBEventsError.notificationRegistration(result)
            }
            iterators.append(iterator)
            // Empty each notification iterator to arm delivery of subsequent events.
            Self.drain(iterator)
        }
    }

    private static func drain(_ iterator: io_iterator_t) {
        while case let service = IOIteratorNext(iterator), service != 0 {
            IOObjectRelease(service)
        }
    }

    deinit {
        for iterator in iterators { IOObjectRelease(iterator) }
        if let port { IONotificationPortDestroy(port) }
    }
}
