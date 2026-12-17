from __future__ import annotations

import threading
from typing import Optional

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk

from .actions import resume_queue
from .diagnostics import DiagnosticEngine, PrinterState


TEXT = {
    "ru": {
        "title": "Аптечка HP M141a",
        "check": "Проверить",
        "language": "Язык",
        "scenario": "Состояние",
        "live": "Компьютер",
        "usb_missing": "USB принтера отключён",
        "cups_stopped": "Служба CUPS остановлена",
        "ipp_stopped": "Служба ipp-usb остановлена",
        "queue_missing": "Очередь не найдена",
        "paused_ready": "Очередь остановлена",
        "paused_not_ready": "Очередь остановлена; принтер не отвечает",
        "unreachable": "Принтер не отвечает",
        "jobs": "Очередь работает, есть задания",
        "ready": "Всё готово к печати",
        "resume": "Возобновить очередь",
        "resume_confirm": "Возобновить HP_M141a? Ожидающие задания могут сразу пойти на печать. Если печать обрывалась, проверьте, какие страницы уже вышли.",
        "evidence": "Что было проверено",
        "action": "Что делать",
        "running": "Проверяем…",
        "resume_failed": "Не удалось возобновить очередь",
        "cancel": "Отмена",
        "demo_confirm": "Возобновить очередь в примере?",
        "address_changed": "HP отвечает по другому адресу или адрес очереди не подтверждён",
        "address_action": "Сверьте адрес HP_M141a в настройках принтеров с рабочим адресом внизу. После переподключения могли измениться порт или имя.",
        "check_failed": "Не удалось прочитать состояние",
        "check_failed_action": "Подробности ошибки приведены ниже. Если утилита запущена через Docker и виден отказ доступа (Access denied) к systemctl/D-Bus, выполните ./run.sh --build и запустите снова через ./run.sh.",
        "resume_error_action": "Проверьте права на управление HP_M141a в CUPS и повторите проверку.",
        "test_note": "Тестовый режим не обращается к вашему принтеру.",
        "copy_report": "Копировать отчёт",
        "copied": "Скопировано",
        "usb_missing_action": "Проверьте кабель и USB-порт. Если принтер завис на USB, выключите его питание на 10 секунд, включите снова или переподключите кабель, затем нажмите «Проверить». Не перезагружайте службы наугад.",
        "cups_action": "Запустите служебное действие для CUPS отдельно, например: sudo systemctl start cups",
        "ipp_action": "Запустите службу ipp-usb отдельно: sudo systemctl start ipp-usb",
        "queue_action": "Проверьте подключение принтера в приложении настройки принтеров или выполните ввод данных принтера заново.",
        "paused_ready_action": "Принтер отвечает, а очередь остановлена. Кнопка ниже возобновит HP_M141a.",
        "paused_not_ready_action": "Сначала проверьте кабель и USB-подключение, затем переподключите принтер. Адрес ipp-usb может смениться с 60000 на 60001.",
        "unreachable_action": "Службы запущены и USB виден, но принтер не отвечает на IPP. Подождите 10–15 секунд после включения или перезапустите питание принтера и переподключите USB. Также проверьте текущий порт и настройки ipp-usb (на этом принтере usb-max-interfaces = 1 помогло опросить сканер).",
        "jobs_action": "Сначала проверьте на бумаге, сколько страниц вышло. Не повторяйте и не отменяйте задание, пока не узнаете, что было напечатано.",
        "ready_action": "Печать должна быть доступна. Можно отправить пробную страницу только если нужно; тестовая версия сама ничего не печатает.",
    },
    "en": {
        "title": "HP M141a First Aid",
        "check": "Check",
        "language": "Language",
        "scenario": "State",
        "live": "Computer",
        "usb_missing": "Printer USB is disconnected",
        "cups_stopped": "CUPS is stopped",
        "ipp_stopped": "ipp-usb is stopped",
        "queue_missing": "Queue is missing",
        "paused_ready": "Queue is stopped",
        "paused_not_ready": "Queue is stopped; printer is not responding",
        "unreachable": "Printer is not responding",
        "jobs": "Printer is ready; jobs are present",
        "ready": "Printer is ready",
        "resume": "Resume queue",
        "resume_confirm": "Resume HP_M141a? Waiting jobs may start printing immediately. If printing was interrupted, check which pages came out first.",
        "evidence": "Checks",
        "action": "What to do",
        "running": "Checking…",
        "resume_failed": "Could not resume the queue",
        "cancel": "Cancel",
        "demo_confirm": "Resume the queue in this example?",
        "address_changed": "The HP responds, but the queue address could not be verified",
        "address_action": "Compare the HP_M141a address in printer settings with the working address below. The port or advertised name may have changed.",
        "check_failed": "Could not read the printer status",
        "check_failed_action": "See the error details below. If running via Docker and systemctl/D-Bus reports Access denied, rebuild the image with ./run.sh --build and launch again with ./run.sh.",
        "resume_error_action": "Check your permission to manage HP_M141a in CUPS, then run Check again.",
        "test_note": "Test mode does not access or change your printer.",
        "copy_report": "Copy report",
        "copied": "Copied",
        "usb_missing_action": "Check the cable and USB port. If the printer's USB interface hung, power-cycle the printer for 10 seconds or reconnect the cable, then click Check. Do not restart services by guesswork.",
        "cups_action": "Run the CUPS action separately, for example: sudo systemctl start cups",
        "ipp_action": "Start ipp-usb separately: sudo systemctl start ipp-usb",
        "queue_action": "Check the printer in the desktop printer settings or add the printer again.",
        "paused_ready_action": "The printer responds and only the queue is stopped. You may explicitly resume this queue with the button below.",
        "paused_not_ready_action": "First check the cable and USB connection, then reconnect the printer. The ipp-usb port may change from 60000 to 60001.",
        "unreachable_action": "The services run and USB is visible, but IPP does not respond. Wait 10–15 seconds after power-on, or power-cycle the printer and reconnect USB. Also check the current port and ipp-usb configuration (on this printer, usb-max-interfaces = 1 helped the scanner probe complete).",
        "jobs_action": "First check the printed pages. Do not repeat or cancel the job until you know how many pages came out.",
        "ready_action": "Printing should be available. Send a test page only if needed; this app does not print automatically.",
    },
}

SCENARIOS = {
    "address_changed": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, queue_present=True, queue_paused=True, printer_reachable=True, working_port=60001, cups_uri="ipp://localhost:60000/ipp/print", queue_target_matches=False, evidence=["CUPS URI: ipp://localhost:60000/ipp/print", "HP IPP: ipp://localhost:60001/ipp/print"]),
    "usb_missing": PrinterState(evidence=["USB ID 03f0:0372 not found"]),
    "cups_stopped": PrinterState(usb_present=True, evidence=["USB ID 03f0:0372 found", "cups is not running"]),
    "ipp_stopped": PrinterState(usb_present=True, cups_running=True, evidence=["USB ID 03f0:0372 found", "cups is running", "ipp-usb is not running"]),
    "queue_missing": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, evidence=["Services running", "USB visible", "Queue HP_M141a not found"]),
    "paused_ready": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, queue_present=True, queue_paused=True, printer_reachable=True, working_port=60001, cups_uri="ipp://localhost:60001/ipp/print", evidence=["Queue state: stopped", "ipp-usb responded on port 60001"]),
    "paused_not_ready": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, queue_present=True, queue_paused=True, printer_reachable=False, evidence=["Queue state: stopped", "USB visible", "No ipp-usb response found"]),
    "unreachable": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, queue_present=True, printer_reachable=False, evidence=["USB ID 03f0:0372 found", "Services running", "No IPP response"]),
    "jobs": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, queue_present=True, printer_reachable=True, working_port=60000, jobs=("HP_M141a-123 user print-job",), evidence=["Printer responds", "Waiting job: HP_M141a-123"]),
    "ready": PrinterState(usb_present=True, cups_running=True, ipp_usb_running=True, queue_present=True, printer_reachable=True, working_port=60001, cups_uri="ipp://localhost:60001/ipp/print", evidence=["USB ID 03f0:0372 found", "Services running", "Printer responds on port 60001"]),
}


class FixKitWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, simulate: Optional[str] = None, language: str = "ru"):
        super().__init__(application=app)
        self.set_title("HP M141a First Aid")
        self.set_default_size(620, 520)
        self.set_border_width(16)
        self.language = language
        self.engine = DiagnosticEngine()
        self.simulation_only = simulate is not None
        self.last_diagnosis = None

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(root)

        top = Gtk.Box(spacing=12)
        root.pack_start(top, False, False, 0)

        self.lang_label = Gtk.Label()
        top.pack_start(self.lang_label, False, False, 0)
        self.language_combo = Gtk.ComboBoxText()
        self.language_combo.append("ru", "Русский")
        self.language_combo.append("en", "English")
        self.language_combo.set_active_id(self.language)
        self.language_combo.connect("changed", self.on_language_changed)
        top.pack_start(self.language_combo, False, False, 0)

        self.check_button = Gtk.Button(label=TEXT["ru"]["check"])
        top.pack_end(self.check_button, False, False, 0)
        self.check_button.connect("clicked", self.on_check)

        scenario_row = Gtk.Box(spacing=12)
        root.pack_start(scenario_row, False, False, 0)
        self.scenario_label = Gtk.Label()
        scenario_row.pack_start(self.scenario_label, False, False, 0)
        self.scenario_combo = Gtk.ComboBoxText()
        if not self.simulation_only:
            self.scenario_combo.append("live", self.t("live"))
        for key in SCENARIOS:
            self.scenario_combo.append(key, self.t(key))
        self.scenario_combo.set_active_id(simulate or "live")
        self.scenario_combo.connect("changed", self.on_scenario_changed)
        scenario_row.pack_start(self.scenario_combo, False, False, 0)
        self.test_note = Gtk.Label(label="")
        root.pack_start(self.test_note, False, False, 0)

        self.spinner = Gtk.Spinner()
        root.pack_start(self.spinner, False, False, 0)

        self.result_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.pack_start(self.result_box, True, True, 0)

        self.title_label = Gtk.Label(xalign=0)
        self.title_label.set_line_wrap(True)
        self.result_box.pack_start(self.title_label, False, False, 0)

        self.action_frame = Gtk.Frame(label=TEXT["ru"]["action"])
        self.action_label = Gtk.Label(xalign=0, yalign=0)
        self.action_label.set_line_wrap(True)
        self.action_label.set_margin_start(10)
        self.action_label.set_margin_end(10)
        self.action_label.set_margin_top(8)
        self.action_label.set_margin_bottom(8)
        self.action_frame.add(self.action_label)
        self.result_box.pack_start(self.action_frame, False, False, 0)

        self.evidence_frame = Gtk.Frame(label=TEXT["ru"]["evidence"])
        self.evidence_scroll = Gtk.ScrolledWindow()
        self.evidence_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.evidence_scroll.set_shadow_type(Gtk.ShadowType.NONE)
        self.evidence_label = Gtk.Label(xalign=0, yalign=0)
        self.evidence_label.set_line_wrap(True)
        self.evidence_label.set_selectable(True)
        self.evidence_label.set_margin_start(10)
        self.evidence_label.set_margin_end(10)
        self.evidence_label.set_margin_top(8)
        self.evidence_label.set_margin_bottom(8)
        self.evidence_scroll.add(self.evidence_label)
        self.evidence_frame.add(self.evidence_scroll)
        self.result_box.pack_start(self.evidence_frame, True, True, 0)

        bottom = Gtk.Box(spacing=12)
        root.pack_end(bottom, False, False, 0)

        self.copy_button = Gtk.Button(label=TEXT["ru"]["copy_report"])
        self.copy_button.connect("clicked", self.on_copy_report)
        self.copy_button.set_sensitive(False)
        bottom.pack_start(self.copy_button, False, False, 0)

        self.resume_button = Gtk.Button(label=TEXT["ru"]["resume"])
        self.resume_button.connect("clicked", self.on_resume)
        self.resume_button.set_no_show_all(True)
        self.resume_button.hide()
        bottom.pack_end(self.resume_button, False, False, 0)

        self.update_language_labels()

    def t(self, key: str) -> str:
        return TEXT[self.language][key]

    def update_language_labels(self):
        self.set_title(self.t("title"))
        self.lang_label.set_text(self.t("language"))
        self.scenario_label.set_text(self.t("scenario"))
        for row in self.scenario_combo.get_model():
            row[0] = self.t(row[1])
        self.check_button.set_label(self.t("check"))
        self.action_frame.set_label(self.t("action"))
        self.evidence_frame.set_label(self.t("evidence"))
        self.copy_button.set_label(self.t("copy_report"))
        self.resume_button.set_label(self.t("resume"))
        self.test_note.set_text(self.t("test_note") if self.scenario_combo.get_active_id() != "live" else "")

    def on_language_changed(self, combo: Gtk.ComboBoxText):
        selected = combo.get_active_id()
        if selected:
            self.language = selected
            self.update_language_labels()
            if self.last_diagnosis:
                self.show_diagnosis(self.last_diagnosis)

    def on_scenario_changed(self, *_args):
        self.last_diagnosis = None
        self.copy_button.set_sensitive(False)
        self.copy_button.set_label(self.t("copy_report"))
        self.resume_button.hide()
        self.title_label.set_text("")
        self.action_label.set_text("")
        self.evidence_label.set_text("")
        self.test_note.set_text(self.t("test_note") if self.scenario_combo.get_active_id() != "live" else "")

    def on_check(self, *_args):
        self.run_in_background(self.diagnose_selected())

    def diagnose_selected(self):
        scenario = self.scenario_combo.get_active_id()
        if scenario in SCENARIOS:
            return lambda: self.engine.evaluate(SCENARIOS[scenario])
        if scenario == "live" and not self.simulation_only:
            return self.engine.check
        raise ValueError("Unknown scenario")

    def run_in_background(self, operation):
        self.last_diagnosis = None
        self.copy_button.set_sensitive(False)
        self.copy_button.set_label(self.t("copy_report"))
        self.resume_button.hide()
        self.check_button.set_sensitive(False)
        self.scenario_combo.set_sensitive(False)
        self.spinner.start()
        self.title_label.set_text(self.t("running"))
        self.action_label.set_text("")
        self.evidence_label.set_text("")

        def worker():
            diagnosis = operation()
            GLib.idle_add(self.show_diagnosis, diagnosis)

        threading.Thread(target=worker, daemon=True).start()

    def show_diagnosis(self, diagnosis):
        self.last_diagnosis = diagnosis
        self.scenario_combo.set_sensitive(True)
        self.spinner.stop()
        self.check_button.set_sensitive(True)
        title_keys = {
            "resume_failed": "resume_failed",
            "check_failed": "check_failed",
            "address_changed": "address_changed",
            "usb_missing": "usb_missing",
            "cups_stopped": "cups_stopped",
            "ipp_usb_stopped": "ipp_stopped",
            "queue_missing": "queue_missing",
            "queue_paused_printer_ready": "paused_ready",
            "queue_paused": "paused_not_ready",
            "printer_unreachable": "unreachable",
            "printer_ready_jobs_present": "jobs",
            "printer_ready": "ready",
        }
        action_keys = {
            "resume_failed": "resume_error_action",
            "check_failed": "check_failed_action",
            "address_changed": "address_action",
            "usb_missing": "usb_missing_action",
            "cups_stopped": "cups_action",
            "ipp_usb_stopped": "ipp_action",
            "queue_missing": "queue_action",
            "queue_paused_printer_ready": "paused_ready_action",
            "queue_paused": "paused_not_ready_action",
            "printer_unreachable": "unreachable_action",
            "printer_ready_jobs_present": "jobs_action",
            "printer_ready": "ready_action",
        }
        self.title_label.set_text(self.t(title_keys[diagnosis.code]))
        action = self.t(action_keys[diagnosis.code])
        if diagnosis.has_jobs and diagnosis.code != "printer_ready_jobs_present":
            action += "\n" + self.t("jobs_action")
        self.action_label.set_text(action)
        self.evidence_label.set_text("\n".join(diagnosis.evidence) if diagnosis.evidence else "—")
        self.copy_button.set_label(self.t("copy_report"))
        self.copy_button.set_sensitive(True)
        if diagnosis.action == "resume_queue":
            self.resume_button.show()
        else:
            self.resume_button.hide()

    def format_report(self) -> str:
        parts = [self.title_label.get_text(), self.action_label.get_text(), self.evidence_label.get_text()]
        return "\n\n".join(part for part in parts if part)

    def on_copy_report(self, *_args):
        if not self.last_diagnosis:
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(self.format_report(), -1)
        self.copy_button.set_label(self.t("copied"))

    def on_resume(self, *_args):
        if not self.last_diagnosis or self.last_diagnosis.action != "resume_queue":
            return
        simulated = self.scenario_combo.get_active_id() != "live"
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
            text=self.t("demo_confirm" if simulated else "resume_confirm"),
        )
        dialog.add_button(self.t("cancel"), Gtk.ResponseType.CANCEL)
        dialog.add_button(self.t("resume"), Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        response = dialog.run()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        if simulated:
            self.scenario_combo.set_active_id("ready")
            self.on_check()
        elif not self.simulation_only:
            self.run_in_background(lambda: resume_queue(self.engine))
