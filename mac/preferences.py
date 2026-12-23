#!/usr/bin/python3

import pathlib
import plistlib
import subprocess


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def read_preferences(domain, *options):
    result = run('defaults', *options, 'export', domain, '-', capture_output=True)
    return plistlib.loads(result.stdout)


def merge_preferences(current, updates):
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(current.get(key), dict):
            merge_preferences(current[key], value)
        else:
            current[key] = value


def update_preferences(domain, updates):
    current = read_preferences(domain)
    merge_preferences(current, updates)
    run('defaults', 'import', domain, '-', input=plistlib.dumps(current))


# Enable desktop switching and input source shortcuts. Disable accessibility
# zoom, inversion, contrast and the legacy double-tap Dictation shortcut.
hotkeys = {str(key): {'enabled': False} for key in range(15, 27)}
hotkeys.update({str(key): {'enabled': True} for key in (79, 80, 81, 82)})
hotkeys.update({
    '60': {  # Control-Space: previous input source
        'enabled': True,
        'value': {'type': 'standard', 'parameters': [32, 49, 262144]},
    },
    '61': {  # Control-Option-Space: next input source
        'enabled': True,
        'value': {'type': 'standard', 'parameters': [32, 49, 786432]},
    },
    '164': {
        'enabled': False,
        'value': {'type': 'standard', 'parameters': [65535, 65535, 0]},
    },
})

preferences = {
    'com.apple.dock': {
        'orientation': 'bottom',
        'autohide': True,
        'magnification': True,
        'tilesize': 23.0,
        'largesize': 91.0,
    },
    'com.apple.finder': {
        'NewWindowTarget': 'PfHm',
        'FXPreferredViewStyle': 'Nlsv',
        'FontSizeCategory': 'Custom',
        'DesktopViewSettings': {'IconViewSettings': {'textSize': 16.0}},
        'StandardViewSettings': {
            'ExtendedListViewSettingsV2': {'textSize': 16.0},
            'IconViewSettings': {'textSize': 16.0},
            'ListViewSettings': {'textSize': 16.0},
        },
        'ShowExternalHardDrivesOnDesktop': True,
        'ShowHardDrivesOnDesktop': False,
        'ShowRemovableMediaOnDesktop': False,
    },
    'com.apple.WindowManager': {
        'StageManagerHideWidgets': True,
        'StandardHideWidgets': True,
    },
    'com.apple.spaces': {'spans-displays': True},
    'com.apple.symbolichotkeys': {'AppleSymbolicHotKeys': hotkeys},
}

# Automator Quick Action to launch or activate Rex with Command-Option-T.
service_name = 'Launch Rex app'
rex_app = '/Applications/Rex.app'
service_key = f'(null) - {service_name} - runWorkflowAsService'
preferences['pbs'] = {
    'NSServicesStatus': {
        service_key: {
            'key_equivalent': '@~t',
            'presentation_modes': {
                'ContextMenu': True,
                'ServicesMenu': True,
                'TouchBar': True,
            },
        },
    },
    'ServicesShortcutsPresent': True,
}

if not pathlib.Path(rex_app).is_dir():
    raise SystemExit(f'Rex is missing at {rex_app}')

target = pathlib.Path.home() / 'Library/Services' / (service_name + '.workflow') / 'Contents'
source = pathlib.Path(__file__).resolve().parent / 'rex-shortcut' / (service_name + '.workflow') / 'Contents'
service_files = {filename: plistlib.loads((source / filename).read_bytes())
                 for filename in ('Info.plist', 'document.wflow')}
for filename, data in service_files.items():
    path = target / filename
    if path.exists() and plistlib.loads(path.read_bytes()) != data:
        raise SystemExit(f'Existing Rex service differs: {path}')

target.mkdir(parents=True, exist_ok=True)
for filename, data in service_files.items():
    (target / filename).write_bytes(plistlib.dumps(data))

for domain, updates in preferences.items():
    update_preferences(domain, updates)

# Caps Lock -> Right Control for the generic keyboard and known external
# keyboards. Preserve an existing Caps Lock mapping and other modifier keys.
current = read_preferences('NSGlobalDomain', '-currentHost')
mapping = {'HIDKeyboardModifierMappingSrc': 30064771129,
           'HIDKeyboardModifierMappingDst': 30064771300}
for keyboard in ('0-0-0', '1133-50504-0', '6645-12870-0'):
    key = f'com.apple.keyboard.modifiermapping.{keyboard}'
    entries = current.get(key, [])
    if any(entry.get('HIDKeyboardModifierMappingSrc') == mapping['HIDKeyboardModifierMappingSrc']
           for entry in entries):
        continue
    value = '{ HIDKeyboardModifierMappingSrc = 30064771129; HIDKeyboardModifierMappingDst = 30064771300; }'
    option = '-array-add' if key in current else '-array'
    run('defaults', '-currentHost', 'write', '-g', key, option, value)

run('/usr/bin/osascript', '-e',
    'tell application "System Events" to tell appearance preferences to set dark mode to true')
run('/System/Library/CoreServices/pbs', '-update')
