import AppKit
import Carbon
import os

let logger = Logger(subsystem: "local.rex-hotkey", category: "shortcut")
let hotKeyID = EventHotKeyID(signature: 0x52455848, id: 1) // REXH

func openRex() {
    let workspace = NSWorkspace.shared
    guard let url = workspace.urlForApplication(withBundleIdentifier: "com.superlogical.rex") else {
        logger.error("Rex is not installed")
        return
    }

    let frontmost = workspace.frontmostApplication?.bundleIdentifier ?? "unknown"
    logger.info("Option-Command-T pressed from \(frontmost, privacy: .public)")
    let configuration = NSWorkspace.OpenConfiguration()
    configuration.activates = true
    workspace.openApplication(at: url, configuration: configuration) { _, error in
        if let error {
            logger.error("Could not open Rex: \(error.localizedDescription, privacy: .public)")
        }
    }
}

let application = NSApplication.shared
application.setActivationPolicy(.prohibited)

var eventType = EventTypeSpec(eventClass: OSType(kEventClassKeyboard),
                              eventKind: UInt32(kEventHotKeyPressed))
var handler: EventHandlerRef?
let target = GetApplicationEventTarget()
let handlerStatus = InstallEventHandler(target, { _, event, _ in
    var receivedID = EventHotKeyID()
    let status = GetEventParameter(event, EventParamName(kEventParamDirectObject),
                                   EventParamType(typeEventHotKeyID), nil,
                                   MemoryLayout<EventHotKeyID>.size, nil, &receivedID)
    guard status == noErr, receivedID.signature == hotKeyID.signature,
          receivedID.id == hotKeyID.id else {
        return OSStatus(eventNotHandledErr)
    }
    openRex()
    return noErr
}, 1, &eventType, nil, &handler)

guard handlerStatus == noErr else {
    logger.error("Could not install hotkey handler: \(handlerStatus)")
    exit(EXIT_FAILURE)
}

var hotKey: EventHotKeyRef?
let status = RegisterEventHotKey(UInt32(kVK_ANSI_T), UInt32(optionKey | cmdKey),
                                 hotKeyID, target, UInt32(kEventHotKeyExclusive), &hotKey)
guard status == noErr, let hotKey else {
    logger.error("Could not register Option-Command-T: \(status)")
    exit(EXIT_FAILURE)
}

logger.notice("Registered Option-Command-T")
application.run()
UnregisterEventHotKey(hotKey)
if let handler {
    RemoveEventHandler(handler)
}
