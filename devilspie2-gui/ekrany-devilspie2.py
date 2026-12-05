#!/usr/bin/env python3
"""GTK3 GUI do przypisywania okien programów do monitorów przez Devilspie2."""

import configparser
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

APP_DIR = Path.home() / ".config" / "ekrany-devilspie2"
RULES_FILE = APP_DIR / "rules.json"
LUA_FILE = APP_DIR / "rules.lua"


def monitors():
    try:
        out = subprocess.check_output(["xrandr", "--listmonitors"], text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return [(1, "Ekran 1 (xrandr niedostępny)")]
    found = []
    for line in out.splitlines()[1:]:
        match = re.search(r"(\d+):\s+[+*]*(\S+)\s+(\d+)(?:/\d+)?x(\d+)(?:/\d+)?([+-]\d+)([+-]\d+)", line)
        if match:
            i, name, width, height, x, y = match.groups()
            index = int(i) + 1  # Devilspie2 numeruje monitory od 1, xrandr od 0.
            found.append((index, f"Ekran {index}: {name} ({width}×{height}, {x},{y})"))
    return found or [(1, "Ekran 1")]


def installed_apps():
    """Zbiera widoczne wpisy menu z pakietów systemowych, użytkownika i Flatpaka/Snapa."""
    roots = [
        Path.home() / ".local/share/applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
        Path.home() / ".local/share/flatpak/exports/share/applications",
        Path("/var/lib/flatpak/exports/share/applications"),
        Path("/var/lib/snapd/desktop/applications"),
    ]
    found = {}
    for root in roots:  # lokalne wpisy użytkownika mają pierwszeństwo
        if not root.is_dir():
            continue
        for path in root.rglob("*.desktop"):
            try:
                parser = configparser.ConfigParser(interpolation=None, strict=False)
                parser.read(path, encoding="utf-8")
                entry = parser["Desktop Entry"]
                if entry.get("Type", "Application") != "Application" or entry.getboolean("Hidden", fallback=False) or entry.getboolean("NoDisplay", fallback=False):
                    continue
                raw_exec = entry.get("Exec", "").strip()
                if not raw_exec:
                    continue
                raw_exec = re.sub(r"%(?:[fFuUdDnNickvm]|%)", lambda m: "%" if m.group(0) == "%%" else "", raw_exec)
                found.setdefault(path.stem, {
                    "name": entry.get("Name", path.stem),
                    "command": shlex.join(shlex.split(raw_exec)),
                    # StartupWMClass jest standardowym polem; dodatkowe klucze
                    # pozwalają odczytać deklaracje spotykane w plikach środowisk.
                    "class": (
                        entry.get("StartupWMClass", "").strip()
                        or entry.get("X-GNOME-WMClass", "").strip()
                        or entry.get("X-KDE-WMClass", "").strip()
                    ),
                })
            except (OSError, ValueError, configparser.Error):
                continue
    return sorted(found.values(), key=lambda app: app["name"].casefold())


def lua_quote(value):
    return json.dumps(value, ensure_ascii=False)


class App:
    def __init__(self):
        self.rules = self.load_rules()
        self.screens = monitors()
        self.apps = installed_apps()
        self.proc = None

        self.window = Gtk.Window(title="Programy na ekranach — Devilspie2")
        self.window.set_default_size(900, 760)
        self.window.set_border_width(14)
        self.window.connect("destroy", Gtk.main_quit)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.window.add(root)
        title = Gtk.Label()
        title.set_markup("<span size='x-large' weight='bold'>Programy na ekranach</span>")
        title.set_halign(Gtk.Align.START)
        root.pack_start(title, False, False, 0)
        subtitle = Gtk.Label(label="Wyszukaj program, wybierz ekran i zapisz regułę Devilspie2.")
        subtitle.set_halign(Gtk.Align.START)
        root.pack_start(subtitle, False, False, 0)

        picker = Gtk.Frame(label="Zainstalowane programy")
        root.pack_start(picker, False, True, 0)
        picker_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        picker_box.set_border_width(8)
        picker.add(picker_box)
        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        picker_box.pack_start(search_row, False, False, 0)
        search_row.pack_start(Gtk.Label(label="Szukaj po nazwie:"), False, False, 0)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Zacznij wpisywać nazwę programu…")
        self.search_entry.connect("search-changed", self.filter_apps)
        search_row.pack_start(self.search_entry, True, True, 0)
        rescan = Gtk.Button(label="Skanuj ponownie")
        rescan.connect("clicked", self.rescan_apps)
        search_row.pack_start(rescan, False, False, 0)

        self.app_store = Gtk.ListStore(str, str, str, int)
        self.app_filter = self.app_store.filter_new()
        self.app_filter.set_visible_func(self.app_is_visible)
        self.app_view = Gtk.TreeView(model=self.app_filter)
        self.app_view.set_headers_visible(False)
        self.app_view.get_selection().connect("changed", self.on_app_selected)
        self.app_view.connect("row-activated", self.on_app_activated)
        renderer = Gtk.CellRendererText()
        column = Gtk.TreeViewColumn("Program", renderer, text=0)
        self.app_view.append_column(column)
        app_scroll = Gtk.ScrolledWindow()
        app_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        app_scroll.set_min_content_height(145)
        app_scroll.add(self.app_view)
        picker_box.pack_start(app_scroll, True, True, 0)
        self.populate_apps()

        form = Gtk.Frame(label="Reguła dla wybranego programu")
        root.pack_start(form, False, False, 0)
        grid = Gtk.Grid(column_spacing=8, row_spacing=7)
        grid.set_border_width(8)
        form.add(grid)
        self.command_entry = Gtk.Entry()
        self.command_entry.set_hexpand(True)
        self.class_entry = Gtk.Entry()
        self.class_entry.set_hexpand(True)
        self.screen_combo = Gtk.ComboBoxText()
        self.fill_screens()
        self.x_entry = Gtk.Entry()
        self.x_entry.set_text("40")
        self.x_entry.set_width_chars(7)
        self.y_entry = Gtk.Entry()
        self.y_entry.set_text("40")
        self.y_entry.set_width_chars(7)
        self.add_labeled(grid, "Polecenie uruchomienia", self.command_entry, 0, 0, 3)
        self.add_labeled(grid, "Klasa okna (WM_CLASS)", self.class_entry, 1, 0, 1)
        grid.attach(Gtk.Label(label="Ekran:", xalign=1), 2, 1, 1, 1)
        grid.attach(self.screen_combo, 3, 1, 1, 1)
        refresh_screens = Gtk.Button(label="Odśwież ekrany")
        refresh_screens.connect("clicked", self.refresh_screens)
        grid.attach(refresh_screens, 4, 1, 1, 1)
        grid.attach(Gtk.Label(label="Pozycja X/Y:", xalign=1), 0, 2, 1, 1)
        grid.attach(self.x_entry, 1, 2, 1, 1)
        grid.attach(self.y_entry, 2, 2, 1, 1)
        add_rule = Gtk.Button(label="Dodaj regułę")
        add_rule.connect("clicked", self.add_rule)
        grid.attach(add_rule, 3, 2, 1, 1)

        rules_frame = Gtk.Frame(label="Zapisane reguły")
        root.pack_start(rules_frame, True, True, 0)
        rules_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        rules_box.set_border_width(8)
        rules_frame.add(rules_box)
        self.rule_store = Gtk.ListStore(str, str, str, str, int)
        self.rule_view = Gtk.TreeView(model=self.rule_store)
        self.rule_view.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
        for i, heading in enumerate(("Polecenie", "Klasa okna", "Ekran", "X / Y")):
            cell = Gtk.CellRendererText()
            self.rule_view.append_column(Gtk.TreeViewColumn(heading, cell, text=i))
        rule_scroll = Gtk.ScrolledWindow()
        rule_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        rule_scroll.add(self.rule_view)
        rules_box.pack_start(rule_scroll, True, True, 0)
        rule_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        rules_box.pack_start(rule_buttons, False, False, 0)
        remove = Gtk.Button(label="Usuń zaznaczoną")
        remove.connect("clicked", self.remove_rule)
        rule_buttons.pack_start(remove, False, False, 0)
        save = Gtk.Button(label="Zapisz reguły")
        save.connect("clicked", self.save_rules)
        rule_buttons.pack_end(save, False, False, 0)
        restart = Gtk.Button(label="Zapisz i przeładuj")
        restart.connect("clicked", self.restart_daemon)
        rule_buttons.pack_end(restart, False, False, 0)
        start = Gtk.Button(label="Zapisz i uruchom Devilspie2")
        start.get_style_context().add_class("suggested-action")
        start.connect("clicked", self.start_daemon)
        rule_buttons.pack_end(start, False, False, 0)

        self.status = Gtk.Label(label="Gotowe. Wybierz program z listy albo wpisz jego nazwę w wyszukiwarce.")
        self.status.set_halign(Gtk.Align.START)
        root.pack_start(self.status, False, False, 0)
        note = Gtk.Label(label="WM_CLASS jest pobierana z metadanych pliku .desktop. Jeśli plik jej nie deklaruje, wpisz klasę ręcznie.")
        note.set_halign(Gtk.Align.START)
        note.get_style_context().add_class("dim-label")
        root.pack_start(note, False, False, 0)

        self.update_rules()
        self.window.show_all()

    @staticmethod
    def load_rules():
        try:
            return json.loads(RULES_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    @staticmethod
    def add_labeled(grid, label, widget, row, col, span):
        grid.attach(Gtk.Label(label=label + ":", xalign=1), col, row, 1, 1)
        grid.attach(widget, col + 1, row, span, 1)

    def fill_screens(self, keep_index=None):
        self.screen_combo.remove_all()
        for index, name in self.screens:
            self.screen_combo.append(str(index), name)
        if keep_index and any(index == keep_index for index, _ in self.screens):
            self.screen_combo.set_active_id(str(keep_index))
        elif self.screens:
            self.screen_combo.set_active(0)

    def populate_apps(self):
        self.app_store.clear()
        for i, app in enumerate(self.apps):
            self.app_store.append([app["name"], app["command"], app["class"], i])
        self.app_filter.refilter()

    def app_is_visible(self, model, iter_, _data=None):
        query = self.search_entry.get_text().strip().casefold()
        return query in model.get_value(iter_, 0).casefold()

    def filter_apps(self, *_):
        self.app_filter.refilter()
        count = self.app_filter.iter_n_children(None)
        query = self.search_entry.get_text().strip()
        self.status.set_text(f"Pasujące programy: {count}." if query else f"Wykryto {len(self.apps)} programów.")

    def on_app_selected(self, selection):
        model, iter_ = selection.get_selected()
        if iter_ is None:
            return
        index = model.get_value(iter_, 3)
        app = self.apps[index]
        self.command_entry.set_text(app["command"])
        self.class_entry.set_text(app["class"])
        if not app["class"]:
            self.status.set_text(f"Plik .desktop programu „{app['name']}” nie deklaruje WM_CLASS. Program nie został uruchomiony; klasę możesz wpisać ręcznie.")
        else:
            self.status.set_text(f"Odczytano WM_CLASS z pliku .desktop: {app['class']}.")

    def on_app_activated(self, _view, _path, _column):
        # Zaznaczenie wiersza uzupełnia formularz; dwuklik potwierdza wybór.
        return

    def rescan_apps(self, _button):
        self.apps = installed_apps()
        self.populate_apps()
        self.filter_apps()
        self.status.set_text(f"Ponownie przeskanowano system: znaleziono {len(self.apps)} programów.")

    def refresh_screens(self, _button):
        active_id = self.screen_combo.get_active_id()
        self.screens = monitors()
        self.fill_screens(int(active_id) if active_id else None)
        self.status.set_text(f"Wykryto {len(self.screens)} ekranów.")

    def update_rules(self):
        self.rule_store.clear()
        for index, rule in enumerate(self.rules):
            screen = next((name for monitor, name in self.screens if monitor == rule["monitor"]), f"Ekran {rule['monitor']}")
            self.rule_store.append([rule["command"], rule["class"], screen, f"{rule['x']} / {rule['y']}", index])

    def add_rule(self, _button):
        command = self.command_entry.get_text().strip()
        window_class = self.class_entry.get_text().strip()
        if not command or not window_class:
            self.show_message(Gtk.MessageType.WARNING, "Uzupełnij polecenie uruchomienia i klasę okna (WM_CLASS).")
            return
        try:
            x = int(self.x_entry.get_text())
            y = int(self.y_entry.get_text())
            monitor = int(self.screen_combo.get_active_id())
        except (ValueError, TypeError):
            self.show_message(Gtk.MessageType.WARNING, "Wybierz ekran i wpisz liczbowe wartości X oraz Y.")
            return
        self.rules.append({"command": command, "class": window_class, "monitor": monitor, "x": x, "y": y})
        self.update_rules()
        self.status.set_text("Reguła dodana. Zapisz ją, aby wygenerować konfigurację Devilspie2.")

    def remove_rule(self, _button):
        model, iter_ = self.rule_view.get_selection().get_selected()
        if iter_ is None:
            return
        index = model.get_value(iter_, 4)
        del self.rules[index]
        self.update_rules()

    def save_rules(self, _button=None):
        try:
            APP_DIR.mkdir(parents=True, exist_ok=True)
            RULES_FILE.write_text(json.dumps(self.rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            lines = ["-- Wygenerowane przez Ekrany Devilspie2; edytuj reguły w aplikacji."]
            for rule in self.rules:
                lines.extend([
                    f"if get_window_class() == {lua_quote(rule['class'])} then",
                    f"    set_window_position({rule['x']}, {rule['y']}, {rule['monitor']})",
                    "end",
                ])
            LUA_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.status.set_text(f"Zapisano {len(self.rules)} reguł w {LUA_FILE}.")
            return True
        except OSError as exc:
            self.show_message(Gtk.MessageType.ERROR, f"Nie udało się zapisać konfiguracji: {exc}")
            return False

    def start_daemon(self, _button=None):
        self.save_rules()
        if not self.rules:
            self.show_message(Gtk.MessageType.INFO, "Dodaj przynajmniej jedną regułę przed uruchomieniem Devilspie2.")
            return
        if not shutil.which("devilspie2"):
            self.show_message(Gtk.MessageType.ERROR, "Nie znaleziono polecenia devilspie2 w PATH.")
            return
        if self.proc and self.proc.poll() is None:
            self.status.set_text(f"Devilspie2 już działa (PID {self.proc.pid}).")
            return
        try:
            self.proc = subprocess.Popen(["devilspie2", "--folder", str(APP_DIR)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.status.set_text(f"Devilspie2 uruchomiony (PID {self.proc.pid}).")
        except OSError as exc:
            self.show_message(Gtk.MessageType.ERROR, f"Nie udało się uruchomić Devilspie2: {exc}")

    def restart_daemon(self, _button=None):
        if not self.save_rules():
            return
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        self.start_daemon()

    def show_message(self, kind, message):
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, message_type=kind, buttons=Gtk.ButtonsType.OK, text=message)
        dialog.run()
        dialog.destroy()


if __name__ == "__main__":
    app = App()
    Gtk.main()
