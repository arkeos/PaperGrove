#!/usr/bin/env bash
# Cria dist/deb/papergrove_X.Y.Z_amd64.deb a partir de dist/PaperGrove (pyinstaller packaging/organizador.spec).
# Se models/ existir (python packaging/get_model.py), o modelo semântico vai no pacote.
# Uso, a partir da raiz do repositório:   bash packaging/linux/build_deb.sh
set -euo pipefail
cd "$(dirname "$0")/../.."

PYTHON="${PYTHON:-python3}"
version=$("$PYTHON" -c "import organizador; print(organizador.__version__)")
arch=$(dpkg --print-architecture)
[[ -x dist/PaperGrove/PaperGrove ]] || { echo "Falta dist/PaperGrove: pyinstaller packaging/organizador.spec"; exit 1; }

root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"
install -d "$root"/{DEBIAN,opt,usr/bin,usr/share/applications,usr/share/doc/papergrove}
cp -r dist/PaperGrove "$root/opt/papergrove"
if [[ -f models/multilingual-e5-small/model.onnx ]]; then
  install -d "$root/opt/papergrove/models"
  cp -r models/multilingual-e5-small "$root/opt/papergrove/models/"
else
  echo "AVISO: sem models/ — o pacote não terá o agrupamento semântico (python packaging/get_model.py)"
fi
ln -s /opt/papergrove/PaperGrove "$root/usr/bin/papergrove"
install -m 644 packaging/linux/papergrove.desktop "$root/usr/share/applications/"
install -m 644 packaging/linux/copyright LICENSE "$root/usr/share/doc/papergrove/"
QT_QPA_PLATFORM=offscreen "$PYTHON" - "$root/usr/share/icons/hicolor" <<'PY'
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

icon = QImage("organizador/assets/icon.png")
for size in (16, 24, 32, 48, 64, 128, 256):
    folder = Path(sys.argv[1]) / f"{size}x{size}" / "apps"
    folder.mkdir(parents=True)
    scaled = icon.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    assert scaled.save(str(folder / "papergrove.png")), size
PY
chmod -R u=rwX,go=rX "$root"

# A glibc mínima é a do Ubuntu 22.04, onde o pacote é compilado. As outras dependências são as bibliotecas
# do sistema que o organizador.spec deixa de fora (Python, Qt e PyMuPDF); o test_deb.sh confirma a lista.
# A libgtk-3 só serve para o Qt mostrar as janelas «Abrir pasta» e «Guardar» do GNOME.
cat > "$root/DEBIAN/control" <<CONTROL
Package: papergrove
Version: $version
Architecture: $arch
Maintainer: António Jorge Costa <arkeos@users.noreply.github.com>
Installed-Size: $(du -sk --exclude=DEBIAN "$root" | cut -f1)
Depends: libc6 (>= 2.35), libstdc++6, libgcc-s1, zlib1g, libbz2-1.0, liblzma5, libffi8, libssl3, libsqlite3-0, libexpat1, libuuid1, libzstd1, libbrotli1, libpng16-16, libegl1, libgl1, libopengl0, libdrm2, libgbm1, libfontconfig1, libfreetype6, libharfbuzz0b, libcairo2, libdbus-1-3, libglib2.0-0, libgssapi-krb5-2, libx11-6, libx11-xcb1, libxext6, libxrender1, libxcb1, libxcb-cursor0, libxcb-glx0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-render0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-util1, libxcb-xfixes0, libxcb-xkb1, libxkbcommon0, libxkbcommon-x11-0, libwayland-client0, libwayland-cursor0, libwayland-egl1, xdg-utils
Recommends: libgtk-3-0, fonts-noto-core, fonts-noto-cjk
Section: science
Priority: optional
Homepage: https://github.com/arkeos/PaperGrove
Description: organises PDF research articles by topic
 PaperGrove groups a folder of PDF articles by topic, previews each one and
 exports references as RIS, BibTeX or CSL-JSON for EndNote, Zotero and
 Mendeley. The interface is available in Portuguese, English, French,
 Simplified Chinese and Arabic.
CONTROL

mkdir -p dist/deb
rm -f dist/deb/*.deb
dpkg-deb --root-owner-group -Zxz --build "$root" "dist/deb/papergrove_${version}_${arch}.deb"
