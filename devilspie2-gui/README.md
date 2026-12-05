# Devilspie2 GUI

Graficzne narzędzie GTK3 do przypisywania okien programów do ekranów za pomocą Devilspie2.

## Wymagania

- Python 3 z PyGObject i GTK3 (`gi`)
- Devilspie2
- `xrandr` (zwykle dostarczany przez pakiet `x11-xserver-utils`)
- Sesja pulpitu X11

Instalator sprawdza te zależności. Nie instaluje pakietów systemowych automatycznie.

## Instalacja

W terminalu przejdź do tego katalogu i wykonaj:

```bash
make install
```

Program zostanie umieszczony w `~/.local/bin`, a aktywator w `~/.local/share/applications`. Instalacja nie wymaga uprawnień administratora. Aby zmienić wspólny katalog bazowy, użyj na przykład `make install PREFIX=/inna/sciezka`.

## Uruchomienie i usunięcie

- Z menu aplikacji wybierz **Programy na ekranach**.
- Wersję z tego katalogu uruchom poleceniem `make run`.
- Odinstaluj program i aktywator przez `make uninstall`.

Odinstalowanie pozostawia ustawienia użytkownika w `~/.config/ekrany-devilspie2`.
