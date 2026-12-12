#!/bin/bash
# Cole Curates Studio installer for macOS (Apple silicon or Intel).
# Run from the repo folder:  bash mac/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."
REPO="$(pwd)"
APP_NAME="Cole Curates Studio"
APP="$HOME/Applications/$APP_NAME.app"

say() { printf "\n\033[1;36m==> %s\033[0m\n" "$1"; }

# 1. Homebrew + system tools
if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)"; done
fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is needed first. Install it from https://brew.sh, then run this script again."
  exit 1
fi
say "Installing ffmpeg and Python (skips anything already installed)"
# Plain "ffmpeg" from Homebrew can't burn captions (no libass). ffmpeg-full can.
brew list ffmpeg-full >/dev/null 2>&1 || brew install ffmpeg-full
FF="$(brew --prefix ffmpeg-full)/bin/ffmpeg"
# Capture first: piping straight into grep -q trips pipefail (ffmpeg gets SIGPIPE when grep exits early).
FILTERS="$("$FF" -hide_banner -filters 2>/dev/null || true)"
if ! grep -qE '^ *[A-Z.|]+ +ass +' <<<"$FILTERS"; then
  echo "ffmpeg-full was installed but has no caption (libass) support. Please send this message to Claude."
  exit 1
fi
brew list python@3.12 >/dev/null 2>&1 || brew install python@3.12
PY="$(brew --prefix python@3.12)/bin/python3.12"

# 2. Python environment
say "Setting up the app's Python environment"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt -q

# 3. UI (prebuilt ui/dist is committed; rebuild only if Node is around and sources are newer)
if [ ! -f ui/dist/index.html ]; then
  if command -v npm >/dev/null 2>&1; then (cd ui && npm ci && npm run build); else echo "ui/dist missing and npm not installed: brew install node"; exit 1; fi
fi

# 4. Speech model (one-time ~460 MB download so the first import isn't slow)
say "Downloading the speech-to-text model (one time)"
.venv/bin/python -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')" || true

# 5. App bundle with icon
say "Building $APP_NAME.app"
mkdir -p "$HOME/Applications"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/MacOS/launcher" <<EOF
#!/bin/bash
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/usr/local/opt/ffmpeg-full/bin:/opt/homebrew/bin:/usr/local/bin:\$PATH"
cd "$REPO"
exec "$REPO/.venv/bin/python" "$REPO/app.py" >> "\$HOME/Library/Logs/Cole Curates Studio.log" 2>&1
EOF
chmod +x "$APP/Contents/MacOS/launcher"
ICONSET="$(mktemp -d)/icon.iconset"; mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s mac/icon_1024.png --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) mac/icon_1024.png --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/icon.icns"
cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>$APP_NAME</string>
  <key>CFBundleDisplayName</key><string>$APP_NAME</string>
  <key>CFBundleIdentifier</key><string>com.colecurates.studio</string>
  <key>CFBundleVersion</key><string>0.6.3</string>
  <key>CFBundleShortVersionString</key><string>0.6.3</string>
  <key>CFBundleExecutable</key><string>launcher</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict></plist>
EOF
touch "$APP"

say "Done! Open '$APP_NAME' from your Applications folder (or Spotlight). Drag it to your Dock to keep it handy."
open -R "$APP" || true
