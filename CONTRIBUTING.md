# Cómo colaborar

Gracias por querer mejorar Mis mascotas. Sirven tanto los arreglos pequeños como las
ideas, los dibujos o los avisos de error.

## Avisar de un error o proponer una idea

Abre un *issue*. Si es un error, cuenta qué esperabas, qué pasó, tu distribución y
escritorio, y si usas X11 o Wayland (`echo $XDG_SESSION_TYPE`).

## Enviar un cambio

1. Haz un *fork* y crea una rama con un nombre que diga qué cambia.
2. Instala lo necesario: `sudo apt install python3-pyqt5 wmctrl xdotool x11-utils`.
3. Haz el cambio. Si es grande, abre antes un *issue* para acordarlo.
4. Pasa las pruebas, que no necesitan pantalla:
   ```sh
   python3 pruebas/probar.py
   ```
5. Si tocaste el dibujo, mira el resultado: `python3 herramientas/hoja_de_poses.py poses.png`.
6. Abre un *pull request* que explique qué cambia y por qué. Si se ve, añade una captura.

## Estilo

- Código, comentarios y textos en español.
- Solo Python 3 y PyQt5, sin dependencias de pip.
- Si arreglas un fallo de comportamiento, añade una prueba que lo cubra.

[AGENTS.md](AGENTS.md) explica cómo está organizado el código, qué comportamientos no hay
que romper y los errores ya cometidos. Léelo antes de cambiar el comportamiento.

## Por dónde empezar

- Soporte para Wayland: hoy depende de wmctrl, xprop, xwininfo y xdotool.
- Versión para Windows: habría que sustituir `LectorVentanas`.
- Separar `main.py` en módulos (dibujo, comportamiento, ventanas).
- Un modelo 3D para el gato mediano, como el de la gata.

## Cambiar el modelo 3D

Hace falta Blender 5.2. Genera las imágenes con los comandos de la sección «Morgana en 3D»
de [AGENTS.md](AGENTS.md); el juego completo tarda cerca de una hora. Sube las imágenes,
`zonas.json` y `tacto.json` juntos, para que no queden mezcladas con las anteriores.
