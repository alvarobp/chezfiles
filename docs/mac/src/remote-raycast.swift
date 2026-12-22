import AppKit
import ApplicationServices

var eventTap: CFMachPort?
var redirectedPID: pid_t?

func callback(
    proxy: CGEventTapProxy,
    type: CGEventType,
    event: CGEvent,
    refcon: UnsafeMutableRawPointer?
) -> Unmanaged<CGEvent>? {
    if type == .tapDisabledByTimeout ||
       type == .tapDisabledByUserInput {
        if let eventTap {
            CGEvent.tapEnable(tap: eventTap, enable: true)
        }
        return nil
    }

    let key = event.getIntegerValueField(.keyboardEventKeycode)

    // Space
    guard key == 49 else {
        return Unmanaged.passUnretained(event)
    }

    if type == .keyUp, let pid = redirectedPID {
        event.copy()?.postToPid(pid)
        redirectedPID = nil
        return nil
    }

    let modifiers = event.flags.intersection([
        .maskAlternate, .maskCommand,
        .maskControl, .maskShift
    ])

    guard type == .keyDown,
          modifiers == .maskAlternate,
          let app = NSWorkspace.shared.frontmostApplication,
          app.bundleIdentifier == "com.apple.ScreenSharing"
    else {
        return Unmanaged.passUnretained(event)
    }

    redirectedPID = app.processIdentifier
    event.copy()?.postToPid(app.processIdentifier)

    // Prevent local Raycast from receiving the shortcut.
    return nil
}

let mask = (CGEventMask(1) << CGEventType.keyDown.rawValue)
         | (CGEventMask(1) << CGEventType.keyUp.rawValue)

guard let tap = CGEvent.tapCreate(
    tap: .cghidEventTap,
    place: .headInsertEventTap,
    options: .defaultTap,
    eventsOfInterest: mask,
    callback: callback,
    userInfo: nil
) else {
    print("Unable to create event tap. Check Accessibility permissions.")
    exit(1)
}

eventTap = tap

let source = CFMachPortCreateRunLoopSource(nil, tap, 0)
CFRunLoopAddSource(CFRunLoopGetCurrent(), source, .commonModes)
CGEvent.tapEnable(tap: tap, enable: true)

print("Remote Raycast shortcut filter running.")
CFRunLoopRun()
