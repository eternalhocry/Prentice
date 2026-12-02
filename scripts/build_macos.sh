#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/build" "$ROOT/release"
python3 -m venv "$ROOT/build/macos-venv"
PYTHON="$ROOT/build/macos-venv/bin/python"
"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install -e "$ROOT[build]"

VERSION="$("$PYTHON" -c 'from prentice import __version__; print(__version__)')"
ARCH="$(uname -m)"
if [ "$ARCH" = "x86_64" ]; then
    ARCH="x64"
elif [ "$ARCH" != "arm64" ]; then
    echo "Unsupported macOS architecture: $ARCH" >&2
    exit 2
fi

ICONSET="$ROOT/build/Prentice.iconset"
ICNS="$ROOT/build/Prentice.icns"
"$PYTHON" "$ROOT/scripts/create_macos_icon.py" "$ROOT/Medias/PrenticeLogoG.png" "$ICONSET"
iconutil -c icns "$ICONSET" -o "$ICNS"

RUST_BINARY=""
if command -v cargo >/dev/null 2>&1; then
    (cd "$ROOT/rust" && cargo build --offline --release)
    if [ -f "$ROOT/rust/target/release/prentice-rust-core" ]; then
        RUST_BINARY="$ROOT/rust/target/release/prentice-rust-core"
    fi
else
    echo "Cargo not found; the app will use the Python project-scanner fallback."
fi

set -- \
    --clean --noconfirm --onedir --windowed \
    --name Prentice \
    --icon "$ICNS" \
    --osx-bundle-identifier com.prentice.workbench \
    --collect-data customtkinter \
    --hidden-import PIL._tkinter_finder \
    --add-data "$ROOT/Medias/PrenticeLogoGFULL.png:Medias" \
    --add-data "$ROOT/Medias/PrenticeLogoG.png:Medias" \
    --add-data "$ROOT/Medias/Prentice.ico:Medias" \
    --add-data "$ROOT/Medias/Fonts:Medias/Fonts" \
    --add-data "$ROOT/rust/Cargo.toml:rust" \
    --add-data "$ROOT/rust/src:rust/src" \
    --paths "$ROOT/src" \
    --distpath "$ROOT/dist" \
    --workpath "$ROOT/build/macos-pyinstaller" \
    --specpath "$ROOT/build/macos-spec" \
    "$ROOT/run_prentice.py"
if [ -n "$RUST_BINARY" ]; then
    set -- "$@" --add-binary "$RUST_BINARY:rust/bin"
fi
"$PYTHON" -m PyInstaller "$@"

APP="$ROOT/dist/Prentice.app"
if [ ! -d "$APP" ]; then
    echo "PyInstaller did not create the expected app bundle: $APP" >&2
    exit 1
fi
ARCHIVE="$ROOT/release/Prentice-$VERSION-macos-$ARCH.app.zip"
rm -f "$ARCHIVE"
ditto -c -k --sequesterRsrc --keepParent "$APP" "$ARCHIVE"
echo "macOS app archive created: $ARCHIVE"
