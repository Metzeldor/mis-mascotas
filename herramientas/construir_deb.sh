#!/bin/sh
# Genera el instalador: herramientas/construir_deb.sh [versión] [carpeta de salida]
set -eu
RAIZ=$(cd "$(dirname "$0")/.." && pwd)
VERSION=${1:-1.4}
SALIDA=${2:-$RAIZ/dist}
B=$(mktemp -d); trap 'rm -rf "$B"' EXIT
APP=$B/usr/share/gato-escritorio
mkdir -p "$B/DEBIAN" "$APP" "$B/usr/bin" "$B/usr/share/applications" \
         "$B/usr/share/doc/gato-escritorio" "$SALIDA"
install -m644 "$RAIZ/main.py" "$RAIZ/arbol.py" "$RAIZ/lagartija.py" "$RAIZ/muebles.py" "$RAIZ/pelota.py" "$RAIZ/portatil.py" "$RAIZ/conectar_claude.py" "$RAIZ/icono.png" "$RAIZ/config.json" "$APP/"
for ESTILO in morgana caricatura; do
    [ -f "$RAIZ/$ESTILO/zonas.json" ] || continue
    mkdir -p "$APP/$ESTILO"
    install -m644 "$RAIZ/$ESTILO"/*.png "$RAIZ/$ESTILO"/*.json "$APP/$ESTILO/"
done
install -m644 "$RAIZ/README.md" "$B/usr/share/doc/gato-escritorio/"
install -m644 "$RAIZ/LICENSE" "$B/usr/share/doc/gato-escritorio/copyright"
printf '#!/bin/sh\nexec python3 /usr/share/gato-escritorio/main.py "$@"\n' > "$B/usr/bin/mis-mascotas"
cat > "$B/usr/share/applications/mis-mascotas.desktop" <<F
[Desktop Entry]
Type=Application
Name=Mis mascotas
Comment=Abre los gatos del escritorio o muestra su menú
Exec=mis-mascotas
Icon=/usr/share/gato-escritorio/icono.png
Terminal=false
Categories=Game;
Keywords=gato;gatito;mascota;arbol;navidad;
F
cat > "$B/DEBIAN/control" <<F
Package: gato-escritorio
Version: $VERSION
Section: games
Priority: optional
Architecture: all
Depends: python3 (>= 3.8), python3-pyqt5, wmctrl, xdotool, x11-utils
Recommends: pulseaudio-utils | alsa-utils
Maintainer: Mis mascotas <noreply@example.com>
Description: Gatos que pasean por tu escritorio
 Una gata tranquila y un gato mediano juguetón que caminan por la barra de
 tareas, suben a las ventanas, juegan con un árbol de Navidad y una pelota, y persiguen lagartijas
 y el puntero del ratón.
F
find "$B" -type d -exec chmod 755 {} +
chmod 644 "$B/usr/share/applications/mis-mascotas.desktop"
chmod 755 "$B/usr/bin/mis-mascotas"
dpkg-deb --build --root-owner-group "$B" "$SALIDA/gato-escritorio_${VERSION}_all.deb"
