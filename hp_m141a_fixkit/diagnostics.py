from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from urllib.parse import unquote, urlsplit

QUEUE_NAME = "HP_M141a"
USB_ID = "03f0:0372"


@dataclass
class PrinterState:
    usb_present: bool = False
    cups_running: bool = False
    ipp_usb_running: bool = False
    ipp_usb_status_unknown: bool = False
    queue_present: bool = False
    queue_paused: bool = False
    printer_reachable: bool = False
    working_port: Optional[int] = None
    cups_uri: Optional[str] = None
    jobs: tuple[str, ...] = ()
    evidence: list[str] = field(default_factory=list)
    queue_target_matches: bool = True


class CheckError(RuntimeError):
    def __init__(self, message: str, evidence: tuple[str, ...] = ()):
        super().__init__(message)
        self.evidence = evidence


@dataclass
class Diagnosis:
    severity: str
    code: str
    evidence: tuple[str, ...] = ()
    action: Optional[str] = None
    has_jobs: bool = False


class SystemReader:
    """Read-only access to CUPS, systemd, USB sysfs and local IPP endpoints."""

    def run(self, argv: list[str], timeout: float = 4) -> subprocess.CompletedProcess:
        return subprocess.run(argv, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env={**os.environ, "LC_ALL": "C"})

    def _systemctl_active(self, service: str) -> tuple[Optional[bool], Optional[str]]:
        try:
            result = self.run(["systemctl", "--system", "is-active", service])
        except (OSError, subprocess.SubprocessError) as exc:
            return None, str(exc)
        status = result.stdout.strip()
        if status in {"active", "reloading", "activating"}:
            return True, None
        if status in {"inactive", "failed", "deactivating", "unknown"}:
            return False, None
        detail = result.stderr.strip() or status or f"exit status {result.returncode}"
        return None, detail

    def _cups_running_via_lpstat(self) -> tuple[Optional[bool], Optional[str]]:
        try:
            result = self.run(["lpstat", "-r"])
        except (OSError, subprocess.SubprocessError) as exc:
            return None, str(exc)
        output = " ".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
        if re.search(r"\bscheduler is running\b", output, re.I):
            return True, None
        if re.search(r"\bscheduler is not running\b|connection refused|no such file", output, re.I):
            return False, None
        return None, output or f"exit status {result.returncode}"

    def _usb_present(self) -> bool:
        for device in Path("/sys/bus/usb/devices").iterdir():
            try:
                vendor = (device / "idVendor").read_text().strip()
                product = (device / "idProduct").read_text().strip()
            except (FileNotFoundError, NotADirectoryError, PermissionError):
                continue  # USB interface entry or a device just unplugged
            if f"{vendor}:{product}".lower() == USB_ID:
                return True
        return False

    def _cups_queue(self, state: PrinterState):
        result = self.run(["lpstat", "-p", QUEUE_NAME])
        if result.returncode and re.search(r"unknown destination|invalid destination|does not exist",
                                           result.stderr, re.I):
            state.evidence.append(f"CUPS: {QUEUE_NAME} missing")
            return
        result.check_returncode()
        state.queue_present = True
        status = result.stdout.strip()
        state.evidence.append(status)
        state.queue_paused = bool(re.match(rf"printer {QUEUE_NAME} (?:is )?(disabled|stopped|paused)\b",
                                           status, re.I))

        result = self.run(["lpstat", "-o", QUEUE_NAME])
        result.check_returncode()
        state.jobs = tuple(result.stdout.splitlines())
        state.evidence.extend(state.jobs)

        result = self.run(["lpstat", "-v", QUEUE_NAME])
        result.check_returncode()
        state.cups_uri = result.stdout.partition(":")[2].strip()
        state.evidence.append(f"CUPS URI: {state.cups_uri}")

    def _local_services(self, evidence: Optional[list[str]] = None) -> dict[str, int]:
        try:
            result = self.run(["ippfind", "-T", "2", "_ipp._tcp", "--local", "--path", "^/ipp/print$",
                               "--exec", "/usr/bin/printf", "%s\\t%s\\n", "{service_name}", "{service_port}", ";"])
        except subprocess.TimeoutExpired:
            if evidence is not None:
                evidence.append("ippfind: timed out")
            return {}
        except OSError as exc:
            if evidence is not None:
                evidence.append(f"ippfind: {exc}")
            return {}
        if result.returncode not in {0, 1}:
            detail = (result.stderr or "").strip() or f"exit status {result.returncode}"
            if evidence is not None:
                prefix = "" if detail.lower().startswith("ippfind:") else "ippfind: "
                evidence.append(f"{prefix}{detail}")
            return {}
        services = {}
        for line in result.stdout.splitlines():
            name, _, port = line.rpartition("\t")
            if name and port.isdecimal() and 0 < int(port) < 65536:
                services[name.casefold()] = int(port)
        return services

    def _probe_port(self, port: int) -> bool:
        test_file = Path(__file__).with_name("hp-attributes.test")
        try:
            result = self.run(["ipptool", "-q", "-T", "2", f"ipp://localhost:{port}/ipp/print", str(test_file)])
        except subprocess.TimeoutExpired:
            return False
        return result.returncode == 0

    def _find_printer(self, state: PrinterState):
        uri = urlsplit(state.cups_uri or "")
        host = unquote(uri.hostname or "").casefold().rstrip(".")
        target_port = None
        if uri.scheme == "ipp" and host in {"localhost", "127.0.0.1", "::1"} and uri.path == "/ipp/print":
            target_port = uri.port or 631
            if self._probe_port(target_port):
                state.working_port = target_port
        if state.working_port is None:
            services = self._local_services(state.evidence)
            suffix = "._ipp._tcp.local"
            if uri.scheme in {"ipp", "dnssd"} and host.endswith(suffix):
                target_port = services.get(host[:-len(suffix)])
            candidates = [target_port, *services.values(), *range(60000, 60006)]
            for port in dict.fromkeys(candidates):
                if port and self._probe_port(port):
                    state.working_port = port
                    break
        state.printer_reachable = state.working_port is not None
        state.queue_target_matches = state.printer_reachable and target_port == state.working_port
        if state.printer_reachable:
            state.evidence.append(f"HP IPP: ipp://localhost:{state.working_port}/ipp/print")
        else:
            state.evidence.append("No matching HP IPP response")

    def read(self) -> PrinterState:
        state = PrinterState(usb_present=self._usb_present())
        state.evidence.append(f"USB {USB_ID}: {'present' if state.usb_present else 'absent'}")

        cups_active, cups_err = self._systemctl_active("cups")
        if cups_active is None:
            if cups_err:
                state.evidence.append(f"cups (systemctl): {cups_err}")
            cups_active, lpstat_err = self._cups_running_via_lpstat()
            if cups_active is None:
                if not state.usb_present:
                    return state
                raise CheckError(lpstat_err or cups_err or "Cannot check CUPS status", tuple(state.evidence))
            state.cups_running = cups_active
            state.evidence.append(f"cups (lpstat -r): {'active' if state.cups_running else 'inactive'}")
        else:
            state.cups_running = cups_active
            state.evidence.append(f"cups: {'active' if state.cups_running else 'inactive'}")

        if not state.usb_present:
            if state.cups_running:
                try:
                    self._cups_queue(state)
                except (OSError, subprocess.SubprocessError):
                    pass
            return state

        ipp_active, ipp_err = self._systemctl_active("ipp-usb")
        if ipp_active is None:
            state.ipp_usb_status_unknown = True
            state.evidence.append(f"ipp-usb (systemctl): {ipp_err or 'unavailable'}")
        else:
            state.ipp_usb_running = ipp_active
            state.evidence.append(f"ipp-usb: {'active' if state.ipp_usb_running else 'inactive'}")

        if state.cups_running:
            try:
                self._cups_queue(state)
            except subprocess.CalledProcessError as exc:
                detail = (exc.stderr or "").strip() or str(exc)
                raise CheckError(detail, tuple(state.evidence)) from exc
            except (OSError, subprocess.SubprocessError) as exc:
                raise CheckError(str(exc), tuple(state.evidence)) from exc

        if state.queue_present and (state.ipp_usb_running or state.ipp_usb_status_unknown):
            self._find_printer(state)
            if state.ipp_usb_status_unknown and state.printer_reachable:
                state.ipp_usb_running = True
                state.ipp_usb_status_unknown = False
        return state


class DiagnosticEngine:
    def __init__(self, reader: Optional[SystemReader] = None):
        self.reader = reader or SystemReader()

    def evaluate(self, state: PrinterState) -> Diagnosis:
        diagnosis = self._diagnose(state)
        diagnosis.has_jobs = bool(state.jobs)
        return diagnosis

    def _diagnose(self, state: PrinterState) -> Diagnosis:
        if not state.usb_present:
            return Diagnosis("error", "usb_missing", tuple(state.evidence), "reconnect_usb")
        if not state.cups_running:
            return Diagnosis("error", "cups_stopped", tuple(state.evidence), "start_cups")
        if not state.ipp_usb_running and not state.ipp_usb_status_unknown:
            return Diagnosis("warning", "ipp_usb_stopped", tuple(state.evidence), "start_ipp_usb")
        if not state.queue_present:
            return Diagnosis("warning", "queue_missing", tuple(state.evidence), "add_queue")
        if state.printer_reachable and not state.queue_target_matches:
            return Diagnosis("warning", "address_changed", tuple(state.evidence), "check_queue_uri")
        if state.queue_paused:
            if state.printer_reachable:
                return Diagnosis("success", "queue_paused_printer_ready", tuple(state.evidence), "resume_queue")
            return Diagnosis("warning", "queue_paused", tuple(state.evidence), "check_usb_or_ipp_usb")
        if not state.printer_reachable:
            if state.ipp_usb_status_unknown:
                return Diagnosis("warning", "check_failed", tuple(state.evidence))
            return Diagnosis("warning", "printer_unreachable", tuple(state.evidence), "check_ipp_usb")
        if state.jobs:
            return Diagnosis("info", "printer_ready_jobs_present", tuple(state.evidence), "review_jobs")
        return Diagnosis("success", "printer_ready", tuple(state.evidence), None)

    def check(self) -> Diagnosis:
        try:
            return self.evaluate(self.reader.read())
        except CheckError as exc:
            message = str(exc)
            evidence = (*exc.evidence, message) if message and message not in exc.evidence else exc.evidence
            return Diagnosis("warning", "check_failed", evidence)
        except subprocess.CalledProcessError as exc:
            parts = tuple(part for part in (str(exc), (exc.stderr or "").strip()) if part)
            return Diagnosis("warning", "check_failed", parts)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return Diagnosis("warning", "check_failed", (str(exc),))
