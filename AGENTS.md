# Guía para modificar Mis mascotas

Python 3 + PyQt5, sin imágenes ni dependencias de pip. Código, comentarios y
textos en español. Conserva ese estilo.

## Antes de dar un cambio por bueno

```sh
python3 pruebas/probar.py                        # comportamiento, sin pantalla
python3 herramientas/hoja_de_poses.py poses.png  # mira el PNG si tocaste el dibujo
```

Las pruebas simulan horas de vida en segundos: sustituyen `main.time` por un reloj
falso y llaman a `gata.paso()`. El gato mediano avanza dentro de ese mismo paso.

## Qué ha pedido el dueño (no romper)

- La gata es grande, calmada, lenta y duerme mucho más que el mediano.
- El mediano mide el 70 % de la gata, es más delgado, rápido y juguetón; tiene la
  cola negra, la oreja izquierda blanca, una manchita en el cuerpo y otra que
  sube de su ojo derecho y cubre la mitad interior de la oreja derecha. La gata
  es calicó, copiada de las fotos de Morgana (`calico`): ojos verde oliva, orejas
  grandes, negro de la coronilla al ojo izquierdo con toques naranjas, manchas
  naranjas solo en la grupa y cola tupida a franjas (`FRANJAS_COLA`); patas, pecho
  y lomo blancos. Izquierda y derecha son **las del gato**, y no
  cambian al girarse (`Paleta.espejo`).
- Al agarrarlos, cara y cuerpo se ponen de frente, mirando al usuario.
- Juegan con el árbol **solo** si ya están cerca; nunca van a buscarlo.
- Uno sobre una ventana y otro debajo: el de abajo se levanta y araña la pantalla.
- Solo saltan a ventanas hasta el 40 % de la altura de la pantalla, desde el suelo.
- De vez en cuando aparece una lagartija y los gatos la persiguen. Nunca le hacen
  daño: si la atrapan, juegan un momento y se escapa.
- De vez en cuando comen y beben en el comedero; **después de comer** van al arenero.
- Le lanza la pelota al gatito y él la trae en la boca; la gata juega a veces.
- Siguen el puntero con la mirada y, si se mueve cerca del suelo, lo persiguen un
  rato. Nunca se ponen encima: taparían los clics.
- Cerrado no deja procesos. Ocultos no gastan CPU. No arranca solo con el PC.

## Cómo está organizado

- **Unidades**: cada gato se dibuja en una caja de 100x80 mirando a la derecha, con
  el suelo en y=78. `self.s` convierte unidades a píxeles e incluye el tamaño del
  gato; `self.esc_base` es solo la escala de la pantalla: úsala para distancias.
- **Posición**: `self.x` es el centro y `self.y` los pies, en píxeles lógicos.
- **Plataformas**: tuplas `(x1, x2, y, clave, x_ventana)`. El suelo tiene clave
  `"suelo0"`; las ventanas, su id de X11. `LectorVentanas` las lee cada 500 ms.
- **`Paleta`**: colores y proporciones (`fino`, `k_cabeza`, `calma`, `mancha_*`).
- **`Gato`** es la gata. **`Gatito(Gato)`** es el mediano: añade `modo` y `plan`
  para relacionarse con `self.mama`. Solo la gata tiene temporizadores.
- **Personalidad**: constantes de clase (`PESOS`, `SIESTA`, `GUSTO_ARBOL`,
  `GANAS_SUBIR`...) y los valores de `config.json`.
- **Orden de decisión** en `pensar()`: cazar la lagartija > perseguir > comer y arenero > pelota > puntero > arañar > árbol > lo demás.
- **`Lagartija`** (`lagartija.py`): no tiene temporizador; la mueve `Gato.paso()` y
  cuenta en fotogramas. Los gatos la siguen con `cazar()`.
- **`Comedero`** y **`Arenero`** (`muebles.py`): tampoco tienen temporizador. Los pasos
  están en `Gato.rutina_diaria()`; un sitio está ocupado si la `rutina` del otro gato
  lo dice, sin reservas que liberar. El arenero se pone delante del gato que lo usa.
- **`Pelota`** (`pelota.py`): la mueve `Gato.paso()`. Cada `lanzamiento` hace que cada
  gato decida una vez si va. Si el `portador` deja de "llevar", la pelota se suelta.
- **`Raton`**: lo lee la gata una vez por paso y lo comparten. En las pruebas se
  sustituye `gata.raton.leer`.
- Para interrumpir cualquier juego llama a `dejar_juegos()`.
- **`Mando`**: instancia única por QLocalSocket; muestra el menú.

`config.json` manda sobre `CONFIG_POR_DEFECTO` y `CONFIG_GATITO`: si cambias un
valor por defecto que también está en el archivo, cambia los dos. Instalado en el
sistema, se usa `~/.config/gato-escritorio/config.json`.

## Añadir una pose

1. Dibújala en `dibujar_gato()` (o en una función propia, como `dibujar_rascar`).
2. Añade su zona clicable en `ZONAS`: todo lo que quede fuera se recorta.
3. Si es más alta que la caja, añade la altura extra en `EXTRA_U`.
4. Devuelve su fotograma en `frame_actual()`. Cada uno se guarda en caché: usa
   pocos valores de `f`.
5. Si no debe reflejarse, añádela a la excepción de `actualizar_dibujo()`.

## Errores ya cometidos

- Tras `caer()` o `saltar_a()`, `self.plataforma` es `None`. Sal del paso sin
  llamar a `andar()`.
- Caminar hacia un punto sin margen de llegada hace que el gato gire en cada
  fotograma y parezca temblar. Compara con `self.vel` antes de cambiar `dir`.
- Los saltos se integran a pasos: `saltar_a()` compensa `g/2`. Sin eso, los altos
  se quedan cortos.
- La velocidad se multiplica por el tamaño: un gato pequeño va más lento.
- Las ventanas propias deben estar en `lector.ignorar` o serán plataformas.
- No pruebes con el programa abierto sin cambiar `CANAL`: solo abrirías su menú.

## Ideas pendientes

- Soporte para Wayland. Hoy depende de wmctrl, xprop, xwininfo y xdotool.
- Portarlo a Windows: habría que sustituir `LectorVentanas`.
- Leer las ventanas por eventos en vez de lanzar procesos cada 500 ms.
- Separar `main.py` en módulos (dibujo, comportamiento, ventanas).
