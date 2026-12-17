# HP M141a Fix Kit

A Linux desktop tool for the USB-connected HP LaserJet MFP M141a. Click **Проверить** (Check) to see whether Linux detects the printer, whether it answers a print-protocol request, and whether CUPS has paused its queue. The window opens in Russian and has an English language selector.

## Run with Docker

From a terminal in your graphical session, run this from the repository directory:

```sh
./run.sh
```

The launcher builds the local image `hp-m141a-fixkit:local` on first use. Subsequent launches use that image. Run `./run.sh --build` after editing the Python code or Dockerfile. To start in English, run `./run.sh --language en`.

To try the resume button without connecting to your printer:

```sh
./run.sh --simulate paused_ready
```

Click **Проверить**, then **Возобновить очередь**. Confirming changes the example to the ready state. A window started with a simulated scenario stays in simulation until closed.

The launcher supports a **local Docker Engine on Linux**, run as your desktop user, with a Wayland or authenticated X11/XWayland display. Python, GTK 3, PyGObject and the CUPS client tools come with the image. Live mode uses the host's systemd, CUPS, and ipp-usb installation. Use your account's usual Docker and CUPS permissions.

| What the container uses | How it connects |
| --- | --- |
| Desktop window | The current Wayland socket, or the local X11 socket and session authority file. On X11, the default authority path is `~/.Xauthority`. Set `XAUTHORITY` if your session stores it elsewhere. |
| USB detection | Reads vendor and product IDs from Linux USB sysfs. |
| Host services and discovery | Reads unit status over the host system bus and local DNS-SD advertisements when available. On AppArmor-enabled hosts, live mode passes `--security-opt apparmor=unconfined` so `systemctl` and `ippfind` are not blocked by `docker-default`; simulated and test runs stay confined. If `systemctl` is still unavailable, CUPS status falls back to `lpstat -r`. |
| Printer response | Uses host networking to reach ipp-usb on the host loopback interface. |
| CUPS queue | Uses `/run/cups/cups.sock` and the desktop user's UID. The launcher mounts `/run/cups` and `/etc/passwd` read-only so CUPS can identify the caller, and passes the `/run/cups/certs` group via `--group-add` if the host user already belongs to it. Host CUPS policy controls queue administration. |

Simulated launches use an isolated network and only share the display connection. The **State** selector lets you switch examples. Run `./run.sh --help` for the full scenario list. The demo and tests can run on a Linux desktop without a printer.

## What Check does

- Looks for USB ID `03f0:0372`. Linux identifies this device as **HP LaserJet MFP M139-M142**.
- Reads the state of the `cups` and `ipp-usb` units, the configured address of **HP_M141a**, its paused status and its unfinished jobs.
- Queries the direct queue endpoint or finds locally advertised IPP services. Ports 60000–60005 are also tried as a fallback. A successful IPP **Get-Printer-Attributes** reply must identify the HP model. The result includes the working address when found.
- Offers **Resume queue** when the queue is paused and its address matches the responding HP. Confirmation triggers a fresh check before running `cupsenable HP_M141a`. CUPS can immediately continue waiting jobs.
- If the advertised name or port changes, the window shows the configured and responding addresses for comparison. Address changes, service restarts and configuration edits are left to the user.
- If USB is visible but IPP is unresponsive, the app reports that observation. On the printer used to develop this tool, `usb-max-interfaces = 1` helped the scanner probe complete. The cause of intermittent USB disconnects is still unknown.

If a job stopped partway through a page, check **which pages actually came out** before resuming the queue, retrying, or cancelling the job. A pending job in CUPS cannot tell you how much reached the paper. Check itself only reads state. The application does not submit, cancel or reprint jobs.

## Development and tests

Run the complete simulated suite, including GTK button clicks under a virtual display:

```sh
./run.sh --test
```

This builds a separate test image and runs it with Docker networking disabled, without host service sockets or printer devices. The IPP test uses a fake printer on the container's own loopback interface.

For native development with Python 3.10+, PyGObject and GTK 3 installed, run `python3 run.py --simulate paused_ready`. Native live checks also require `systemctl`, `lpstat`, `ippfind`, `ipptool` and `cupsenable`.

Add read-only checks and diagnoses in `hp_m141a_fixkit/diagnostics.py`. Put confirmed commands in `hp_m141a_fixkit/actions.py`, and add the corresponding text and example state in `hp_m141a_fixkit/app.py`. Cover new behaviour with a simulated regression test under `tests/`.

For an optional application menu entry, with `~/.local/bin` on the desktop session's PATH, run these commands from this directory:

```sh
mkdir -p ~/.local/bin ~/.local/share/applications
ln -s "$PWD/run.sh" ~/.local/bin/hp-m141a-fixkit
install -m 644 hp-m141a-fixkit.desktop ~/.local/share/applications/
```
