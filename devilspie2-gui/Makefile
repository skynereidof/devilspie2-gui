# Lokalny instalator GTK3 GUI do Devilspie2.
# Uruchom polecenia z katalogu devilspie2-gui.

PREFIX ?= $(HOME)/.local
PYTHON ?= /usr/bin/python3

SOURCE_DIR := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
APP_NAME := devilspie2-gui
BIN_DIR := $(PREFIX)/bin
APP_FILE := $(BIN_DIR)/ekrany-devilspie2.py
DESKTOP_DIR := $(PREFIX)/share/applications
DESKTOP_FILE := $(DESKTOP_DIR)/$(APP_NAME).desktop
DESKTOP_SOURCE := $(SOURCE_DIR)/$(APP_NAME).desktop
SCRIPT_SOURCE := $(SOURCE_DIR)/ekrany-devilspie2.py

.PHONY: help check install uninstall run

help:
	@echo "Instalator Devilspie2 GUI"
	@echo "  make check      sprawdź zależności"
	@echo "  make install    zainstaluj lokalnie dla użytkownika"
	@echo "  make uninstall  odinstaluj aplikację i aktywator"
	@echo "  make run        uruchom wersję z tego katalogu"
	@echo "  PREFIX=ścieżka  zmień katalog instalacji (domyślnie ~/.local)"

check:
	@command -v "$(PYTHON)" >/dev/null || { echo "Błąd: nie znaleziono Pythona: $(PYTHON)"; exit 1; }
	@$(PYTHON) -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk; print("Zależność GTK3: OK")' || { echo "Błąd: Python wymaga PyGObject i GTK3 (moduł gi)."; exit 1; }
	@command -v devilspie2 >/dev/null || { echo "Błąd: zainstaluj Devilspie2 i dodaj je do PATH."; exit 1; }
	@command -v xrandr >/dev/null || { echo "Błąd: polecenie xrandr jest wymagane do wykrywania ekranów."; exit 1; }
	@echo "Wszystkie wymagane zależności są dostępne."

install: check
	@install -d "$(BIN_DIR)" "$(DESKTOP_DIR)"
	@install -m 755 "$(SCRIPT_SOURCE)" "$(APP_FILE)"
	@sed 's|^Exec=.*|Exec=$(PYTHON) $(APP_FILE)|' "$(DESKTOP_SOURCE)" > "$(DESKTOP_FILE).tmp"
	@install -m 644 "$(DESKTOP_FILE).tmp" "$(DESKTOP_FILE)"
	@rm -f "$(DESKTOP_FILE).tmp"
	@if command -v desktop-file-validate >/dev/null 2>&1; then desktop-file-validate "$(DESKTOP_FILE)"; fi
	@echo "Program: $(APP_FILE)"
	@echo "Aktywator menu: $(DESKTOP_FILE)"

uninstall:
	@rm -f "$(APP_FILE)" "$(DESKTOP_FILE)" "$(DESKTOP_FILE).tmp"
	@rmdir "$(BIN_DIR)" 2>/dev/null || true
	@echo "Usunięto program i aktywator. Ustawienia w ~/.config/ekrany-devilspie2 pozostawiono."

run: check
	@$(PYTHON) "$(SCRIPT_SOURCE)"
