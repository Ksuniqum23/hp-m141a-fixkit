import time
import unittest
from unittest.mock import patch

from hp_m141a_fixkit.__main__ import FixKitApp
from hp_m141a_fixkit.app import GLib, Gtk, SCENARIOS


@unittest.skipUnless(Gtk.init_check(None)[0], "requires a display (Docker tests use Xvfb)")
class SimulatedWindowTests(unittest.TestCase):
    def setUp(self):
        # Guard both Check and Resume, even if a future change bypasses the model.
        self.commands = self.enter_mock(patch("subprocess.run", side_effect=AssertionError("live command")))
        self.live_read = self.enter_mock(patch("hp_m141a_fixkit.diagnostics.SystemReader.read",
                                               side_effect=AssertionError("live diagnostic")))
        self.app = FixKitApp(simulate="paused_ready")
        self.app.register(None)
        self.app.activate()
        self.window = self.app.get_active_window()
        self.addCleanup(self.window.destroy)

    def enter_mock(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def wait_for_result(self):
        deadline = time.monotonic() + 3
        while self.window.last_diagnosis is None and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(0.001)
        self.assertIsNotNone(self.window.last_diagnosis)

    def test_check_every_scenario_in_both_languages(self):
        window = self.window
        self.assertTrue(window.check_button.get_mapped())
        self.assertFalse(window.scenario_combo.set_active_id("live"))
        for language in ("ru", "en"):
            window.language_combo.set_active_id(language)
            for scenario in SCENARIOS:
                with self.subTest(language=language, scenario=scenario):
                    window.scenario_combo.set_active_id(scenario)
                    window.check_button.clicked()
                    self.wait_for_result()
                    self.assertEqual(window.title_label.get_text(), window.t(scenario))
                    self.assertEqual(window.resume_button.get_visible(), scenario == "paused_ready")
        self.commands.assert_not_called()
        self.live_read.assert_not_called()

    def test_resume_and_cancel_only_change_the_example(self):
        window = self.window
        window.check_button.clicked()
        self.wait_for_result()
        window.language_combo.set_active_id("en")
        self.assertEqual(window.title_label.get_text(), "Queue is stopped")
        with patch.object(Gtk.MessageDialog, "run", return_value=Gtk.ResponseType.CANCEL):
            window.resume_button.clicked()
        self.assertEqual(window.scenario_combo.get_active_id(), "paused_ready")
        with patch.object(Gtk.MessageDialog, "run", return_value=Gtk.ResponseType.OK):
            window.resume_button.clicked()
        self.wait_for_result()
        self.assertEqual(window.scenario_combo.get_active_id(), "ready")
        self.assertFalse(window.resume_button.get_visible())
        self.commands.assert_not_called()
        self.live_read.assert_not_called()

    def test_copy_report_button_copies_diagnosis(self):
        window = self.window
        self.assertFalse(window.copy_button.get_sensitive())
        window.check_button.clicked()
        self.wait_for_result()
        self.assertTrue(window.copy_button.get_sensitive())
        window.copy_button.clicked()
        self.assertEqual(window.copy_button.get_label(), window.t("copied"))
        self.assertIn(window.title_label.get_text(), window.format_report())
        self.assertIn("ipp-usb responded on port 60001", window.format_report())
