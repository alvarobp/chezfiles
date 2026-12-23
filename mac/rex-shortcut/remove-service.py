#!/usr/bin/python3

import pathlib
import plistlib
import shutil
import subprocess

service_name = 'Launch Rex app'
service_key = f'(null) - {service_name} - runWorkflowAsService'
workflow = pathlib.Path.home() / 'Library/Services' / (service_name + '.workflow')

# Remove only this service's settings, retaining other Services preferences.
result = subprocess.run(['/usr/bin/defaults', 'export', 'pbs', '-'],
                        capture_output=True, check=True)
preferences = plistlib.loads(result.stdout)
services = preferences.get('NSServicesStatus', {})
changed = service_key in services
if changed:
    del services[service_key]

if changed:
    subprocess.run(['/usr/bin/defaults', 'import', 'pbs', '-'],
                   input=plistlib.dumps(preferences), check=True)

if workflow.exists():
    shutil.rmtree(workflow)
    changed = True

if changed:
    subprocess.run(['/System/Library/CoreServices/pbs', '-update'], check=True)
    print('Removed the legacy Rex Automator service.')
