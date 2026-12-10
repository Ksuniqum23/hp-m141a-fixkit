from __future__ import annotations

import argparse
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, Gtk

from .app import FixKitWindow, SCENARIOS


class FixKitApp(Gtk.Application):
    def __init__(self, simulate: str | None = None, language: str = "ru"):
        super().__init__(application_id="org.hpm141a.fixkit", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.simulate = simulate
        self.language = language

    def do_activate(self):
        window = FixKitWindow(self, simulate=self.simulate, language=self.language)
        window.show_all()
        window.present()


def main():
    parser = argparse.ArgumentParser(description="HP M141a First Aid")
    parser.add_argument("--simulate", choices=["live", *SCENARIOS], default="live")
    parser.add_argument("--language", choices=["ru", "en"], default="ru")
    args = parser.parse_args()

    app = FixKitApp(
        simulate=None if args.simulate == "live" else args.simulate,
        language=args.language,
    )
    raise SystemExit(app.run([sys.argv[0]]))


if __name__ == "__main__":
    main()
