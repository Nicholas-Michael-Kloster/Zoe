#!/usr/bin/env bash
set -euo pipefail

HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if [ -x "$HOME/bin/zoe-app" ]; then
  APP_BIN="$HOME/bin/zoe-app"
else
  APP_BIN="$HERE/zoe-desktop"
  chmod +x "$APP_BIN"
fi

ICON_PNG="$HERE/icon.png"
ICON_SVG=""
if [ ! -f "$ICON_PNG" ] && [ -f "$HERE/../../assets/branding/nuclide/tile-dark-caustic-mineral-squircle.png" ]; then
  ICON_PNG="$(cd "$HERE/../.." && pwd)/assets/branding/nuclide/tile-dark-caustic-mineral-squircle.png"
elif [ ! -f "$ICON_PNG" ] && [ -f "$HERE/../../assets/branding/zoe-gem.png" ]; then
  ICON_PNG="$(cd "$HERE/../.." && pwd)/assets/branding/zoe-gem.png"
fi
if [ -f "$HERE/../../assets/branding/nuclide/tile-dark-caustic-mineral.svg" ]; then
  ICON_SVG="$(cd "$HERE/../.." && pwd)/assets/branding/nuclide/tile-dark-caustic-mineral.svg"
elif [ -f "$HERE/branding/nuclide/tile-dark-caustic-mineral.svg" ]; then
  ICON_SVG="$HERE/branding/nuclide/tile-dark-caustic-mineral.svg"
fi

HICOLOR="$HOME/.local/share/icons/hicolor"
for sz in 16 24 32 48 64 128 192 256 512; do
  mkdir -p "$HICOLOR/${sz}x${sz}/apps"
done
mkdir -p "$HICOLOR/scalable/apps"

if [ -f "$ICON_PNG" ]; then
  python3 - "$ICON_PNG" "$HICOLOR" << 'PYEOF' || cp -f "$ICON_PNG" "$HICOLOR/512x512/apps/zoe-desktop.png"
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1])
hicolor = Path(sys.argv[2])
sizes = (16, 24, 32, 48, 64, 128, 192, 256, 512)
try:
    from PIL import Image  # type: ignore

    with Image.open(src) as im:
        rgba = im.convert("RGBA")
        for sz in sizes:
            out = hicolor / f"{sz}x{sz}" / "apps" / "zoe-desktop.png"
            resized = rgba.resize((sz, sz), getattr(Image, "Resampling", Image).LANCZOS)
            resized.save(out, format="PNG")
except Exception:
    for sz in sizes:
        shutil.copy2(src, hicolor / f"{sz}x{sz}" / "apps" / "zoe-desktop.png")
PYEOF
fi

if [ -n "$ICON_SVG" ] && [ -f "$ICON_SVG" ]; then
  cp -f "$ICON_SVG" "$HICOLOR/scalable/apps/zoe-desktop.svg"
fi

if [ -f /usr/share/icons/hicolor/index.theme ] && [ ! -f "$HICOLOR/index.theme" ]; then
  cp /usr/share/icons/hicolor/index.theme "$HICOLOR/index.theme"
fi
gtk-update-icon-cache -f -t "$HICOLOR" >/dev/null 2>&1 || true

mkdir -p "$HOME/.local/share/applications"
DESKTOP_FILE="$HOME/.local/share/applications/zoe-desktop.desktop"

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Zoe
GenericName=Zoe by Nuclide Research
Comment=Unified Zoe Program: Talk, Voice Studio, Video Call, 9 Sisters, Dorothy 3D Brain, ELIZA, Clara, ABLATION, GEM Desktop & Frontier OS
Exec=$APP_BIN
Icon=zoe-desktop
Terminal=false
Categories=Science;Education;AudioVideo;Utility;
StartupNotify=true
StartupWMClass=zoe-desktop
EOF

chmod 0755 "$DESKTOP_FILE"
update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1 || true

if [ -d "$HOME/Desktop" ]; then
  DESKTOP_SHORTCUT="$HOME/Desktop/Zoe.desktop"
  cp -f "$DESKTOP_FILE" "$DESKTOP_SHORTCUT"
  chmod 0755 "$DESKTOP_SHORTCUT"
  gio set "$DESKTOP_SHORTCUT" metadata::trusted true >/dev/null 2>&1 || true
fi

echo "Installed unified Zoe Desktop launcher and hicolor icons at $DESKTOP_FILE"
