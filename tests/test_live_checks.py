import subprocess
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from hp_m141a_fixkit.actions import resume_queue
from hp_m141a_fixkit.app import SCENARIOS
from hp_m141a_fixkit.diagnostics import DiagnosticEngine, SystemReader


class LiveChecksWithFakes(unittest.TestCase):
    def read_endpoint(self, uri):
        reader = SystemReader()
        state = replace(SCENARIOS["paused_ready"], cups_uri=uri, working_port=None, evidence=[])
        services = subprocess.CompletedProcess([], 0, "HP new (USB)\t60123\n", "")
        with patch.object(reader, "run", return_value=services), \
             patch.object(reader, "_probe_port", side_effect=lambda port: port == 60123):
            reader._find_printer(state)
        return state

    def test_old_port_and_old_service_name_block_resume(self):
        for uri in ("ipp://localhost:60000/ipp/print", "dnssd://HP%20old._ipp._tcp.local/"):
            with self.subTest(uri=uri):
                state = self.read_endpoint(uri)
                self.assertEqual(state.working_port, 60123)
                self.assertEqual(DiagnosticEngine().evaluate(state).code, "address_changed")

    def test_current_service_name_matches_discovered_port(self):
        state = self.read_endpoint("dnssd://HP%20new%20(USB)._ipp._tcp.local./?uuid=123")
        self.assertEqual(DiagnosticEngine().evaluate(state).action, "resume_queue")

    def test_timeout_disables_actions(self):
        reader = Mock()
        reader.read.side_effect = subprocess.TimeoutExpired(["lpstat"], 4)
        diagnosis = DiagnosticEngine(reader).check()
        self.assertEqual(diagnosis.code, "check_failed")
        self.assertIsNone(diagnosis.action)

    @patch("subprocess.run")
    def test_confirmed_resume_rechecks_and_targets_one_queue(self, run):
        reader = Mock()
        reader.read.return_value = SCENARIOS["paused_not_ready"]
        self.assertEqual(resume_queue(DiagnosticEngine(reader)).code, "queue_paused")
        run.assert_not_called()
        reader.read.side_effect = [SCENARIOS["paused_ready"], SCENARIOS["ready"]]
        run.return_value = subprocess.CompletedProcess([], 0, "", "")
        updated = resume_queue(DiagnosticEngine(reader))
        self.assertEqual(updated.code, "printer_ready")
        self.assertIn("cupsenable HP_M141a: OK", updated.evidence)
        self.assertEqual(run.call_args.args[0], ["cupsenable", "HP_M141a"])
        self.assertEqual(run.call_count, 1)

    def test_paused_queue_keeps_job_warning(self):
        state = replace(SCENARIOS["paused_ready"], jobs=("HP_M141a-42",))
        self.assertTrue(DiagnosticEngine().evaluate(state).has_jobs)

    def test_systemctl_access_denied_falls_back_to_lpstat_and_ipp_probe(self):
        reader = SystemReader()

        def fake_run(argv, timeout=4):
            if argv[:3] == ["systemctl", "--system", "is-active"]:
                return subprocess.CompletedProcess(argv, 1, "", "Failed to retrieve unit state: Access denied\n")
            if argv == ["lpstat", "-r"]:
                return subprocess.CompletedProcess(argv, 0, "scheduler is running\n", "")
            if argv == ["lpstat", "-p", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "printer HP_M141a disabled since Thu 17 Dec 2026 -\n", "")
            if argv == ["lpstat", "-o", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "", "")
            if argv == ["lpstat", "-v", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "device for HP_M141a: ipp://localhost:60001/ipp/print\n", "")
            raise AssertionError(f"Unexpected command: {argv}")

        with patch.object(reader, "_usb_present", return_value=True), \
             patch.object(reader, "run", side_effect=fake_run), \
             patch.object(reader, "_probe_port", side_effect=lambda port: port == 60001):
            diagnosis = DiagnosticEngine(reader).check()
        self.assertEqual(diagnosis.code, "queue_paused_printer_ready")
        self.assertEqual(diagnosis.action, "resume_queue")
        self.assertIn("cups (lpstat -r): active", diagnosis.evidence)
        self.assertIn("HP IPP: ipp://localhost:60001/ipp/print", diagnosis.evidence)

    def test_systemctl_access_denied_detects_stopped_cups_via_lpstat(self):
        reader = SystemReader()

        def fake_run(argv, timeout=4):
            if argv[:3] == ["systemctl", "--system", "is-active"]:
                return subprocess.CompletedProcess(argv, 1, "", "Failed to retrieve unit state: Access denied\n")
            if argv == ["lpstat", "-r"]:
                return subprocess.CompletedProcess(argv, 0, "scheduler is not running\n", "")
            raise AssertionError(f"Unexpected command: {argv}")

        with patch.object(reader, "_usb_present", return_value=True), \
             patch.object(reader, "run", side_effect=fake_run):
            diagnosis = DiagnosticEngine(reader).check()
        self.assertEqual(diagnosis.code, "cups_stopped")
        self.assertIn("cups (lpstat -r): inactive", diagnosis.evidence)

    def test_systemctl_access_denied_with_unreachable_printer_preserves_evidence(self):
        reader = SystemReader()

        def fake_run(argv, timeout=4):
            if argv[:3] == ["systemctl", "--system", "is-active"]:
                return subprocess.CompletedProcess(argv, 1, "", "Failed to retrieve unit state: Access denied\n")
            if argv == ["lpstat", "-r"]:
                return subprocess.CompletedProcess(argv, 0, "scheduler is running\n", "")
            if argv == ["lpstat", "-p", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "printer HP_M141a is idle.  enabled since Thu 17 Dec 2026\n", "")
            if argv == ["lpstat", "-o", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "", "")
            if argv == ["lpstat", "-v", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "device for HP_M141a: ipp://HP%20M141a._ipp._tcp.local/\n", "")
            if argv[0] == "ippfind":
                return subprocess.CompletedProcess(argv, 2, "", "ippfind: Unable to use Bonjour: Access denied\n")
            raise AssertionError(f"Unexpected command: {argv}")

        with patch.object(reader, "_usb_present", return_value=True), \
             patch.object(reader, "run", side_effect=fake_run), \
             patch.object(reader, "_probe_port", return_value=False):
            diagnosis = DiagnosticEngine(reader).check()
        self.assertEqual(diagnosis.code, "check_failed")
        self.assertIsNone(diagnosis.action)
        self.assertIn("USB 03f0:0372: present", diagnosis.evidence)
        self.assertIn("cups (lpstat -r): active", diagnosis.evidence)
        self.assertIn("ipp-usb (systemctl): Failed to retrieve unit state: Access denied", diagnosis.evidence)
        self.assertIn("ippfind: Unable to use Bonjour: Access denied", diagnosis.evidence)
        self.assertIn("No matching HP IPP response", diagnosis.evidence)

    def test_usb_missing_still_reports_waiting_jobs(self):
        reader = SystemReader()

        def fake_run(argv, timeout=4):
            if argv == ["systemctl", "--system", "is-active", "cups"]:
                return subprocess.CompletedProcess(argv, 0, "active\n", "")
            if argv == ["lpstat", "-p", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "printer HP_M141a is idle.  enabled since Thu 17 Dec 2026\n", "")
            if argv == ["lpstat", "-o", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "HP_M141a-77 ksu 1024 Thu 17 Dec 2026\n", "")
            if argv == ["lpstat", "-v", "HP_M141a"]:
                return subprocess.CompletedProcess(argv, 0, "device for HP_M141a: ipp://HP%20M141a._ipp._tcp.local/\n", "")
            raise AssertionError(f"Unexpected command: {argv}")

        with patch.object(reader, "_usb_present", return_value=False), \
             patch.object(reader, "run", side_effect=fake_run):
            diagnosis = DiagnosticEngine(reader).check()
        self.assertEqual(diagnosis.code, "usb_missing")
        self.assertTrue(diagnosis.has_jobs)
        self.assertIn("HP_M141a-77 ksu 1024 Thu 17 Dec 2026", diagnosis.evidence)
