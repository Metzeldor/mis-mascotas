# Mis mascotas

Una gata tranquila, un gato mediano juguetón y un árbol de Navidad que viven en
tu escritorio Linux. A veces aparece una lagartija y la persiguen.
Comen y beben en su comedero y después van al arenero.

La gata es un modelo 3D hecho por código con Blender; la app usa sus imágenes ya
generadas, así que no necesitas Blender para ejecutarla. Lo demás se dibuja con QPainter.

![Poses de la gata](modelo3d/muestra_poses.png)

## Probarlo

```sh
sudo apt install python3-pyqt5 wmctrl xdotool x11-utils
python3 main.py
```

Si ya está abierto, ejecutarlo otra vez muestra el menú (llamar, dormir, ocultar,
cerrar). Necesita una sesión X11; en Wayland solo caminan por el suelo.

En `config.json`, `"estilo": "caricatura"` la convierte en un dibujo animado, `"modelo_3d": false` cambia la gata 3D por la dibujada y
`"activo": false` dentro de `"gatito"` deja solo a la gata.

## Caricias

Frota el puntero sobre la gata, sin pulsar, o haz clic:

- **Cabeza**: le gusta y, si paras, pide más.
- **Cuerpo**: ronronea.
- **Cola, patas o vientre**: se molesta, araña y se aparta de un salto.

Se quitan con `"activo": false` dentro de `"caricias"`; el sonido, con `"sonido": false`.

## Comedero y arenero

Arrástralos a los lados para cambiarlos de sitio. Un clic rellena el comedero o
limpia el arenero; el comedero vacío se rellena solo al cabo de medio minuto.

## Pelota y ratón

Arrastra la pelota y suéltala para lanzarla: el gato mediano suele traértela. Si
mueves el puntero cerca del suelo, lo persiguen. Ambas cosas se quitan en el menú.

## Claude Code

Si usas Claude Code, los gatos pueden reaccionar: el mediano teclea en un portátil
mientras Claude trabaja, arañan la pantalla si espera tu respuesta y saltan cuando
termina.

```sh
python3 conectar_claude.py            # conectar
python3 conectar_claude.py --quitar   # desconectar
```

Con el paquete instalado, el archivo está en `/usr/share/gato-escritorio/`. Añade
avisos (hooks) a `~/.claude/settings.json` que solo escriben una palabra en una
carpeta temporal; no leen la conversación. Con las mascotas cerradas no hacen nada.

## Archivos

| Archivo | Contenido |
|---|---|
| `main.py` | Dibujo de los gatos, comportamiento, lectura de ventanas y menú |
| `arbol.py` | Árbol de Navidad: dibujo, balanceo y luces |
| `lagartija.py` | Lagartija que aparece de vez en cuando y los gatos persiguen |
| `muebles.py` | Comedero (comida y agua) y arenero |
| `pelota.py` | Pelota: física, lanzamiento con el ratón y dibujo |
| `portatil.py` | Portátil que aparece mientras Claude Code trabaja |
| `conectar_claude.py` | Conecta o desconecta los avisos de Claude Code |
| `modelo3d/` | Modelo 3D de la gata y sus poses (Blender 5.2) |
| `morgana/` | Imágenes de la gata realista y mapa de zonas para las caricias |
| `caricatura/` | Lo mismo, en versión dibujo animado |
| `config.json` | Ajustes: tamaño, colores, velocidad, altura de salto... |
| `pruebas/` | Pruebas automáticas; no necesitan pantalla |
| `herramientas/hoja_de_poses.py` | Dibuja todas las poses en un PNG |
| `herramientas/zonas_morgana.py` | Comprueba las imágenes 3D y calcula sus zonas de clic |
| `herramientas/construir_deb.sh` | Genera el instalador `.deb` |
| `AGENTS.md` | Guía técnica para quien modifique el código (persona o IA) |

## Colaborar

Toda ayuda es bienvenida. Empieza por [CONTRIBUTING.md](CONTRIBUTING.md).

Licencia MIT.
