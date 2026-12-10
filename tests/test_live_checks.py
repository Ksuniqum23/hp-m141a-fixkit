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
