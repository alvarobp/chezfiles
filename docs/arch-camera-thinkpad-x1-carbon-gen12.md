# Arch Camera (ThinkPad X1 Carbon Gen 12)

How to get the built-in webcam working on Arch, from a fresh install to usable video in Google Meet.

The camera is a MIPI sensor (OmniVision OV08X40) behind the Intel IPU6 (`8086:7d19`), not a USB webcam. The kernel drivers (`intel_ipu6`, `intel_ipu6_isys`, `ov08x40`) work out of the box, but the many `/dev/video*` nodes only give raw sensor data. You need libcamera (software ISP) + PipeWire to get a picture.

Tested with kernel 7.3, libcamera 0.7.2, PipeWire 1.6.12, Brave.

## Check the kernel side

```
journalctl -k -b | grep -iE 'ipu6|ov08x40'
```

It should show `Found supported sensor OVTI08F4:00` and `Connected 1 cameras`.

## Install the userspace stack

```
sudo pacman -S libcamera libcamera-ipa libcamera-tools pipewire-libcamera gst-plugin-libcamera
systemctl --user restart pipewire wireplumber
```

Test it:

```
cam -l                      # should list "Internal front camera"
cam -c1 --capture=10        # should report frames at ~30 fps
qcam                        # live preview
```

If frames are black, open the **physical privacy shutter** above the screen.

## Enable the camera in the browser

Apps must use the camera through PipeWire, not `/dev/video*`.

- Brave / Chromium / Chrome: `brave://flags` (or `chrome://flags`) > enable **PipeWire Camera support** > **fully restart the browser**. Flags only apply on restart.
- Firefox: `about:config` > `media.webrtc.camera.allow-pipewire` = `true`.

In Meet, pick **Built-in Front Camera**.

## Use CPU processing instead of GPU

By default the libcamera software ISP uses the GPU, which draws thin pink horizontal lines every 151 rows (8 strips per frame). CPU mode has no lines and still runs at 30 fps.

`~/.config/systemd/user/wireplumber.service.d/libcamera-cpu-isp.conf`:

```ini
[Service]
# libcamera GPU soft-ISP draws pink lines every 151 rows on the OV08X40; CPU mode is clean at 30fps
Environment=LIBCAMERA_SOFTISP_MODE=cpu
```

## Install a tuning file for the sensor

Without a sensor-specific profile, libcamera uses a generic `uncalibrated.yaml`, which looks flat and greyish. This profile fixes the black level (measured with the shutter closed: 64/1023 on all channels) and boosts saturation via a colour correction matrix.

`/etc/libcamera/ipa/simple/ov08x40.yaml`:

```yaml
# SPDX-License-Identifier: CC0-1.0
# Hand-made tuning for OV08X40 (ThinkPad X1 Carbon Gen 12), libcamera simple/soft ISP.
%YAML 1.1
---
version: 1
algorithms:
  # Measured with shutter closed: 64/1023 on all channels -> 4096 on 16-bit scale.
  - BlackLevel:
      blackLevel: 4096
  - Awb:
  # Saturation boost 1.3 (rows sum to 1 so whites stay neutral).
  - Ccm:
      ccms:
        - ct: 6500
          ccm: [  1.2103, -0.1761, -0.0342,
                 -0.0897,  1.1239, -0.0342,
                 -0.0897, -0.1761,  1.2658 ]
  - Adjust:
  - Agc:
...
```

Check it's picked up with `journalctl --user -u wireplumber | grep 'Using tuning file'`.

## Keep contrast raised

The default contrast looks foggy. libcamera has no setting for it: the tuning file can't set it, and libcamera resets it to 1.0 every time a stream starts. So a small user service re-applies it whenever the camera starts streaming.

`~/.local/bin/camera-contrast` (make it executable):

```bash
#!/usr/bin/env bash
# Apply libcamera (OV08X40 / soft ISP) contrast each time the camera starts streaming.
# The node doesn't report current Props, so act on idle->running transitions (and new node ids).
TARGET="${CAMERA_CONTRAST:-1.25}"
last=""
while true; do
  id=$(pw-cli ls Node 2>/dev/null | awk '/^\tid /{gsub(",","",$2); id=$2} /node.name = "libcamera_input/{print id; exit}')
  state=""
  [ -n "$id" ] && pw-cli info "$id" 2>/dev/null | grep -q 'state: "running"' && state=running
  now="$id:$state"
  if [ "$state" = running ] && [ "$now" != "$last" ]; then
    sleep 1   # let the stream finish starting so the control isn't overwritten
    pw-cli set-param "$id" Props "{ contrast = $TARGET }" >/dev/null 2>&1 \
      && echo "stream started on node $id: set contrast=$TARGET"
  fi
  last="$now"
  sleep 2
done
```

`~/.config/systemd/user/camera-contrast.service`:

```ini
[Unit]
Description=Keep built-in camera (libcamera) contrast at a fixed value
After=wireplumber.service

[Service]
Environment=CAMERA_CONTRAST=1.25
ExecStart=%h/.local/bin/camera-contrast
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
```

## Apply everything

```
chmod +x ~/.local/bin/camera-contrast
systemctl --user daemon-reload
systemctl --user enable --now camera-contrast
systemctl --user restart wireplumber
```

Then reload Meet.

## Tweaks

- Contrast: change `CAMERA_CONTRAST` in the service (range 0–2), then `systemctl --user daemon-reload && systemctl --user restart camera-contrast`.
- Saturation: change the CCM. For saturation `s`, each diagonal entry is `s + (1 - s) * w` and each off-diagonal entry is `(1 - s) * w`, where `w` is the luma weight of the column (R 0.299, G 0.587, B 0.114).
- Try a tuning file without installing it: `LIBCAMERA_IPA_CONFIG_PATH=/some/dir cam -c1 --capture=40 --file=frame#.ppm` with the file at `/some/dir/simple/ov08x40.yaml`. The camera must not be in use by any app.
- Blown-out backgrounds: auto-exposure meters for your face, so a bright wall behind you clips. Light in front of you helps more than any setting.

## Troubleshooting

- **Meet stuck on "Camera is starting" / "Camera not found" after it worked once**: the camera stream in WirePlumber hung. Run `systemctl --user restart wireplumber` and reload Meet.
- **"Camera not found" right after enabling the browser flag**: the browser wasn't fully restarted. `pkill brave` and start again.
- **Black image**: the privacy shutter is closed.
- **`cam -l` lists nothing**: some app (or PipeWire) is streaming from the camera. Close camera tabs first.
