#!/bin/sh
set -eu

repo=$(dirname "$(readlink -f -- "$0")")
image=hp-m141a-fixkit:local

fail() { echo "$*" >&2; exit 1; }
usage() {
    echo "Usage: $0 [--simulate SCENARIO] [--language ru|en]"
    echo "       $0 --build | --test | --help"
    echo "Scenarios: live, usb_missing, cups_stopped, ipp_stopped, queue_missing,"
    echo "          paused_ready, paused_not_ready, unreachable, jobs, ready, address_changed"
}

case "${1:-}" in
    -h|--help) usage; exit 0 ;;
    --build|--test)
        [ "$#" -eq 1 ] || fail "Use $1 on its own."
        if [ "$1" = --build ]; then
            exec docker build --target runtime -t "$image" "$repo"
        fi
        docker build --target test -t hp-m141a-fixkit:test "$repo"
        exec docker run --rm --init --network none --cap-drop ALL --security-opt no-new-privileges hp-m141a-fixkit:test
        ;;
esac

scenario=live
language=ru
while [ "$#" -gt 0 ]; do
    case "$1" in
        --simulate) [ "$#" -ge 2 ] || fail "Missing scenario."; scenario=$2; shift ;;
        --simulate=*) scenario=${1#*=} ;;
        --language) [ "$#" -ge 2 ] || fail "Missing language."; language=$2; shift ;;
        --language=*) language=${1#*=} ;;
        *) usage >&2; fail "Unknown option: $1" ;;
    esac
    shift
done
case "$scenario" in
    live|usb_missing|cups_stopped|ipp_stopped|queue_missing|paused_ready|paused_not_ready|unreachable|jobs|ready|address_changed) ;;
    *) fail "Unknown scenario: $scenario" ;;
esac
case "$language" in ru|en) ;; *) fail "Choose --language ru or --language en." ;; esac

uid=$(id -u)
gid=$(id -g)
set -- run --rm --init --user "$uid:$gid" --cap-drop ALL --security-opt no-new-privileges \
    --read-only --tmpfs /tmp:mode=1777 --tmpfs "/run/fixkit:mode=0700,uid=$uid,gid=$gid" \
    -e XDG_RUNTIME_DIR=/run/fixkit -e GSETTINGS_BACKEND=memory -e NO_AT_BRIDGE=1

case "${WAYLAND_DISPLAY:-}" in
    /*) wayland=$WAYLAND_DISPLAY ;;
    ?*) wayland=${XDG_RUNTIME_DIR:-/run/user/$uid}/$WAYLAND_DISPLAY ;;
    *) wayland='' ;;
esac
if [ -S "$wayland" ]; then
    set -- "$@" -e GDK_BACKEND=wayland -e WAYLAND_DISPLAY=/run/fixkit/wayland \
        --mount "type=bind,src=$wayland,dst=/run/fixkit/wayland,readonly"
else
    case "${DISPLAY:-}" in
        :*|unix:*) display_number=${DISPLAY#*:}; display_number=${display_number%%.*} ;;
        *) fail "Run from a local Wayland or X11 desktop session." ;;
    esac
    case "$display_number" in ''|*[!0-9]*) fail "Invalid local DISPLAY: $DISPLAY" ;; esac
    x_socket=/tmp/.X11-unix/X$display_number
    x_auth=${XAUTHORITY:-$HOME/.Xauthority}
    [ -S "$x_socket" ] || fail "X11 display socket missing: $x_socket"
    [ -r "$x_auth" ] || fail "Set XAUTHORITY to your desktop session's X11 authority file."
    set -- "$@" -e GDK_BACKEND=x11 -e "DISPLAY=:$display_number" -e XAUTHORITY=/run/fixkit/Xauthority \
        --hostname "$(uname -n)" --mount "type=bind,src=$x_socket,dst=$x_socket,readonly" \
        --mount "type=bind,src=$x_auth,dst=/run/fixkit/Xauthority,readonly"
fi

if [ "$scenario" = live ]; then
    set -- "$@" --network host -e CUPS_SERVER=/run/cups/cups.sock \
        --mount type=bind,src=/etc/passwd,dst=/etc/passwd,readonly
    if [ -r /sys/module/apparmor/parameters/enabled ] && [ "$(cat /sys/module/apparmor/parameters/enabled)" = Y ]; then
        set -- "$@" --security-opt apparmor=unconfined
    fi
    if [ -S /run/dbus/system_bus_socket ]; then
        set -- "$@" --mount type=bind,src=/run/dbus/system_bus_socket,dst=/run/dbus/system_bus_socket,readonly
    fi
    if [ -d /run/cups ]; then
        set -- "$@" --mount type=bind,src=/run/cups,dst=/run/cups,readonly
        if [ -d /run/cups/certs ]; then
            cups_gid=$(stat -c %g /run/cups/certs 2>/dev/null || true)
            if [ -n "$cups_gid" ]; then
                case " $(id -G) " in
                    *" $cups_gid "*) set -- "$@" --group-add "$cups_gid" ;;
                esac
            fi
        fi
    fi
else
    set -- "$@" --network none
fi

if ! docker image inspect "$image" >/dev/null 2>&1; then
    docker build --target runtime -t "$image" "$repo"
fi
exec docker "$@" "$image" --simulate "$scenario" --language "$language"
