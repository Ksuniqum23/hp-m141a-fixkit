import unittest

from hp_m141a_fixkit.app import SCENARIOS
from hp_m141a_fixkit.diagnostics import DiagnosticEngine, PrinterState


class DiagnosticEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = DiagnosticEngine(reader=object())

    def test_paused_queue_with_responsive_printer_offers_resume(self):
        diagnosis = self.engine.evaluate(SCENARIOS["paused_ready"])
        self.assertEqual(diagnosis.code, "queue_paused_printer_ready")
        self.assertEqual(diagnosis.action, "resume_queue")

    def test_paused_queue_without_printer_does_not_offer_resume(self):
        diagnosis = self.engine.evaluate(SCENARIOS["paused_not_ready"])
        self.assertEqual(diagnosis.code, "queue_paused")
        self.assertNotEqual(diagnosis.action, "resume_queue")

    def test_usb_missing_is_highest_priority(self):
        diagnosis = self.engine.evaluate(SCENARIOS["usb_missing"])
        self.assertEqual(diagnosis.code, "usb_missing")

    def test_waiting_jobs_are_not_automatically_reprinted(self):
        diagnosis = self.engine.evaluate(SCENARIOS["jobs"])
        self.assertEqual(diagnosis.code, "printer_ready_jobs_present")
        self.assertEqual(diagnosis.action, "review_jobs")

    def test_ready_state(self):
        diagnosis = self.engine.evaluate(SCENARIOS["ready"])
        self.assertEqual(diagnosis.code, "printer_ready")
        self.assertIsNone(diagnosis.action)

    def test_engine_check_never_mutates_fake_reader_state(self):
        class ReadOnlyReader:
            def __init__(self):
                self.calls = 0

            def read(self):
                self.calls += 1
                return PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True,
                                    queue_present=True, printer_reachable=True)

        reader = ReadOnlyReader()
        engine = DiagnosticEngine(reader=reader)
        diagnosis = engine.check()
        self.assertEqual(reader.calls, 1)
        self.assertEqual(diagnosis.code, "printer_ready")


if __name__ == "__main__":
    unittest.main()
