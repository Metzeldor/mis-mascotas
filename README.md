# Mis mascotas

Una gata tranquila, un gato mediano juguetón y un árbol de Navidad que viven en
tu escritorio Linux. Todo está dibujado por código con QPainter: no hay imágenes.

## Probarlo

```sh
sudo apt install python3-pyqt5 wmctrl xdotool x11-utils
python3 main.py
```

Si ya está abierto, ejecutarlo otra vez muestra el menú (llamar, dormir, ocultar,
cerrar). Necesita una sesión X11; en Wayland solo caminan por el suelo.

## Archivos

| Archivo | Contenido |
|---|---|
| `main.py` | Dibujo de los gatos, comportamiento, lectura de ventanas y menú |
| `arbol.py` | Árbol de Navidad: dibujo, balanceo y luces |
| `config.json` | Ajustes: tamaño, colores, velocidad, altura de salto... |
| `pruebas/` | Pruebas automáticas; no necesitan pantalla |
| `herramientas/hoja_de_poses.py` | Dibuja todas las poses en un PNG |
| `herramientas/construir_deb.sh` | Genera el instalador `.deb` |
| `AGENTS.md` | Guía técnica para quien modifique el código (persona o IA) |

Licencia MIT.
