# Calibre TTS Read Aloud MPRIS2 plugin

Exposes Read Aloud controls to MPRIS2/DBUS to allow for remote play/pause support

- Allows for control via KDE Connect or other MPRIS2 compatible control source.

## Files

- `TTS_MPRIS.zip` — Calibre plugin
- `Plugins/__init__.py` — Plugin source

---

## Install
1. Create Plugin Zip from sources
```bash
cd Plugin
zip -q ../TTS_MPRIS.zip __init__.py
cd ..
```
2. Install plugin via GUI or:
```bash
calibre-customize -a TTS_MPRIS.zip
```

