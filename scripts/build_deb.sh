#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/build" "$ROOT/release"
python3 -m venv "$ROOT/build/linux-venv"
PYTHON="$ROOT/build/linux-venv/bin/python"
"$PYTHON" -m pip install --upgrade pip
"$PYTHON" -m pip install -e "$ROOT[build]"

VERSION="$("$PYTHON" -c 'from prentice import __version__; print(__version__)')"
ARCH="$(dpkg --print-architecture)"
if [ "$ARCH" != "amd64" ]; then
    echo "This builder currently creates amd64 packages; detected $ARCH." >&2
    exit 2
fi
if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "dpkg-deb was not found. Install the dpkg-dev package." >&2
    exit 2
fi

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
    --workpath "$ROOT/build/linux-pyinstaller" \
    --specpath "$ROOT/build/linux-spec" \
    "$ROOT/run_prentice.py"
if [ -n "$RUST_BINARY" ]; then
    set -- "$@" --add-binary "$RUST_BINARY:rust/bin"
fi
"$PYTHON" -m PyInstaller "$@"

STAGE="$ROOT/build/deb-root"
rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/opt/prentice" "$STAGE/usr/bin"
mkdir -p "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/512x512/apps"
cp -a "$ROOT/dist/Prentice/." "$STAGE/opt/prentice/"
cat > "$STAGE/usr/bin/prentice" <<'EOF'
#!/bin/sh
exec /opt/prentice/Prentice "$@"
EOF
chmod 0755 "$STAGE/usr/bin/prentice"

"$PYTHON" - "$ROOT/Medias/PrenticeLogoG.png" "$STAGE/usr/share/icons/hicolor/512x512/apps/prentice.png" <<'PY'
import sys
from PIL import Image
source = Image.open(sys.argv[1]).convert("RGBA")
source.thumbnail((512, 512), Image.Resampling.LANCZOS)
canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
canvas.alpha_composite(source, ((512 - source.width) // 2, (512 - source.height) // 2))
canvas.save(sys.argv[2], format="PNG", optimize=True)
PY

cat > "$STAGE/usr/share/applications/com.prentice.workbench.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Prentice
Comment=Local developer workbench
Exec=prentice %U
Icon=prentice
Terminal=false
Categories=Development;IDE;
StartupNotify=true
EOF

MAINTAINER="$(printenv PRENTICE_MAINTAINER || true)"
if [ -z "$MAINTAINER" ]; then
    MAINTAINER="Prentice Project"
fi
cat > "$STAGE/DEBIAN/control" <<EOF
Package: prentice
Version: $VERSION
Section: devel
Priority: optional
Architecture: $ARCH
Maintainer: $MAINTAINER
Depends: libc6 (>= 2.39), libx11-6, libxext6, libxrender1, libxft2, libfontconfig1, libxcb1
Description: Local multi-purpose developer workbench
 Prentice brings project discovery, Git status, task running, source search,
 data tools, diagnostics, and a local terminal into one desktop application.
EOF
chmod 0644 "$STAGE/DEBIAN/control"

PACKAGE="$ROOT/release/prentice_$VERSION"_"$ARCH".deb
rm -f "$PACKAGE"
dpkg-deb --build --root-owner-group "$STAGE" "$PACKAGE"
echo "Debian package created: $PACKAGE"
