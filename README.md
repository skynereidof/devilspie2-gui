# Devilspie2 GUI

A GTK3-based graphical tool for assigning application windows to specific screens using Devilspie2.

## Requirements

- Python 3 with PyGObject and GTK3 (`gi`)
- Devilspie2
- `xrandr` (usually provided by the `x11-xserver-utils` package)
- An X11 desktop session

The installer checks for these dependencies but does not automatically install system packages.

## Installation

In your terminal, navigate to this directory and run:

```bash
make install
```

The program will be placed in `~/.local/bin`, and the application launcher in `~/.local/share/applications`. Installation does not require administrator (root) privileges. To change the base installation directory, use, for example: `make install PREFIX=/other/path`.

## Running and Removal

- Select **Programy na ekranach** (Programs on Screens) from your application menu.
- To run the version located in this directory, use the command `make run`.
- To remove the program and its launcher, use `make uninstall`.

Uninstalling does not remove user settings, which are stored in `~/.config/ekrany-devilspie2`.
