#!/usr/bin/env bash
set -euo pipefail

HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
APP_BIN="$HERE/zoe-desktop"
ICON_PATH="$HERE/icon.png"
if [ ! -f "$ICON_PATH" ] && [ -f "$HERE/../../assets/branding/nuclide/tile-dark-caustic-mineral-squircle.png" ]; then
  ICON_PATH="$(cd "$HERE/../.." && pwd)/assets/branding/nuclide/tile-dark-caustic-mineral-squircle.png"
elif [ ! -f "$ICON_PATH" ] && [ -f "$HERE/../../assets/branding/zoe-gem.png" ]; then
  ICON_PATH="$(cd "$HERE/../.." && pwd)/assets/branding/zoe-gem.png"
fi
chmod +x "$APP_BIN"

mkdir -p "$HOME/.local/share/applications"
DESKTOP_FILE="$HOME/.local/share/applications/zoe-desktop.desktop"

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Zoe by Nuclide Research
GenericName=All-in-One Zoe Voice, Video & Research Studio
Comment=Unified Zoe Program: Talk, Voice Studio, Video Call, 9 Sisters, Dorothy 3D Brain, ELIZA, Clara, ABLATION, GEM Desktop & Frontier OS
Exec="$APP_BIN"
Icon=$ICON_PATH
Terminal=false
Categories=Science;Education;AudioVideo;Utility;
StartupNotify=true
EOF

chmod +x "$DESKTOP_FILE"
if [ -d "$HOME/Desktop" ]; then
  cp "$DESKTOP_FILE" "$HOME/Desktop/Zoe.desktop"
  chmod +x "$HOME/Desktop/Zoe.desktop"
fi
echo "Installed unified Zoe Desktop launcher at $DESKTOP_FILE"
