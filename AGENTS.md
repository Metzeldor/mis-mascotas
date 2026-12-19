# Guía para modificar Mis mascotas

Python 3 + PyQt5, sin dependencias de pip. Todo se dibuja por código salvo la gata,
que usa imágenes 3D (`morgana/`) a petición del dueño. Código, comentarios y textos
en español. Conserva ese estilo.

## Antes de dar un cambio por bueno

```sh
python3 pruebas/probar.py                        # comportamiento, sin pantalla
python3 herramientas/hoja_de_poses.py poses.png  # mira el PNG si tocaste el dibujo
```

Las pruebas simulan horas de vida en segundos: sustituyen `main.time` por un reloj
falso y llaman a `gata.paso()`. El gato mediano avanza dentro de ese mismo paso.

## Qué ha pedido el dueño (no romper)

- La gata es grande, calmada y duerme mucho más que el mediano; anda a ritmo normal.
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
  daño. La gata, si está despierta, la acecha agachada (`ACECHA`) y juega de 2 a 4 rondas
  (`rondas`): la atrapa, se le escurre y vuelve a por ella, hasta que se escapa.
- De vez en cuando comen y beben en el comedero; **después de comer** van al arenero.
- Le lanza la pelota al gatito y él la trae en la boca; la gata juega a veces.
- Siguen el puntero con la mirada y, si se mueve cerca del suelo, lo persiguen un
  rato. Nunca se ponen encima: taparían los clics.
- **Caricias** (19 dic 2026): si el puntero le frota la cabeza, le gusta y pide más; el
  cuerpo, ronronea; la cola, las patas o el vientre, se molesta, araña y se aparta de un salto.
- Reaccionan a Claude Code: el mediano teclea en un portátil mientras trabaja, los
  dos arañan la pantalla si espera una respuesta y saltan cuando termina. La gata
  dormida casi nunca se levanta. Los avisos nunca llevan texto de la conversación.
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
- **Orden de decisión** en `pensar()`: cazar la lagartija > perseguir > comer y arenero >
  Claude espera o termina > pelota > Claude trabaja > puntero > arañar > árbol > lo demás.
- **`Lagartija`** (`lagartija.py`): no tiene temporizador; la mueve `Gato.paso()` y
  cuenta en fotogramas. Los gatos la siguen con `cazar()`.
- **`Comedero`** y **`Arenero`** (`muebles.py`): tampoco tienen temporizador. Los pasos
  están en `Gato.rutina_diaria()`; un sitio está ocupado si la `rutina` del otro gato
  lo dice, sin reservas que liberar. El arenero se pone delante del gato que lo usa.
- **`Pelota`** (`pelota.py`): la mueve `Gato.paso()`. Cada `lanzamiento` hace que cada
  gato decida una vez si va. Si el `portador` deja de "llevar", la pelota se suelta.
- **`Raton`**: lo lee la gata una vez por paso y lo comparten. En las pruebas se
  sustituye `gata.raton.leer`.
- **`Portatil`** (`portatil.py`): lee `$XDG_RUNTIME_DIR/gato-escritorio/<pid>`, una
  palabra por sesión de Claude Code. `numero` cambia con cada aviso y cada gato decide
  una vez en `atender_claude()`. Los hooks los pone `conectar_claude.py`.
- **Caricias**: `rozar()` (puntero sin pulsar) y el clic llaman a `tocar(zona)`;
  `atender_caricia()` va lo primero en `pensar()`. La zona sale de `tacto.json`, que
  escribe `modelo3d/tacto.py` (`blender -b --factory-startup -P modelo3d/tacto.py -- morgana`)
  con la posición de cada hueso: repítelo si regeneras imágenes. Cruzarla deprisa o dejar
  el puntero quieto no cuenta. Se apagan con `caricias.activo`.
- Para interrumpir cualquier juego llama a `dejar_juegos()`.
- **`Mando`**: instancia única por QLocalSocket; muestra el menú.

`config.json` manda sobre `CONFIG_POR_DEFECTO` y `CONFIG_GATITO`: si cambias un
valor por defecto que también está en el archivo, cambia los dos. Instalado en el
sistema, se usa `~/.config/gato-escritorio/config.json`.

## Morgana en 3D

- **Estilos** (`estilo` en `config.json`): `realista` (`morgana/`, la que prefiere el dueño
  desde el 19 dic 2026) y `caricatura` (`caricatura/`; se genera con `ESTILO=caricatura`).
- **Andar**: secuencia de gato real: trasera, delantera del **mismo** lado, trasera y
  delantera del otro; la trasera pisa casi en la huella de la delantera. El largo del paso
  sale de `ZANCADA` en `renderizar.py`, que usa `velocidad` 1.9: si cambias una, cambia la
  otra y regenera `caminar`, o patinará.
- **Velocidad**: primero la pidió lenta; desde el 19 dic 2026, a ritmo normal (`cadencia`
  0.9, un ciclo en ~1 s). `cadencia` acelera patas y avance a la vez: no hace patinar.
- **Sin tirones**: el pie despega y pisa a la velocidad del suelo y los ángulos usan `ciclo()`
  (Catmull-Rom), que no se frena en cada clave. Las delanteras acaban detrás del hombro y la
  zarpa pasa rasante; más alta parece un caballo. Las patas se centran bajo la cadera y el
  hombro (x -0.49 y 0.235): más juntas, el dueño las vio mal.
- **Cola**: al andar es una capa aparte (`cola_*.png`, `ALTURAS` x `VAIVEN`, más ancha que el
  cuerpo) que se pinta detrás; la mueve la clase `Cola`. El dueño no la quiere siempre en
  alto: casi siempre baja, con poco movimiento. Quieta, da un coletazo a ratos (`COLETAZO`).
- **Tamaño**: pidió los dibujos más grandes: `escala` 2.2 en su PC (la automática daba 1.6).
- **CPU**: pidió que use el 50 % de un núcleo. `cpu_max` es un tope, no un gasto fijo:
  `cuadro()` dibuja entre paso y paso (posición, patas, respiración y rebote) y `Freno`
  baja los fotogramas si se pasa. `paso()` sigue decidiendo cada `intervalo_ms`.
- La app cuenta cuántas imágenes por fotograma hay (`fino`); `ALTURAS`, `VAIVEN`, `LADO` y
  `COLETAZO` deben valer lo mismo en `main.py` y en `renderizar.py`.

- `modelo3d/morgana.py` es el modelo (cara gruñona: `GRUNONA`; orejas: `OREJA_ALTO`,
  `OREJA_ANCHO`; cuerpo: `GORDURA`, `PATAS`, `COLA`) y `modelo3d/renderizar.py`, las poses. Hace falta Blender 5.2.
- El dueño la quiere gorda, con patas y cola gruesas, cara de
  gruñona, orejas pequeñas y nada puntiagudas (sin llegar a redondas: parecen de oso) y
  poses realistas, comparadas con las fotos de Morgana.
- Para regenerar, borra los PNG que cambien (los que existen no se repiten) y:
  ```sh
  nice -n 19 blender -b --factory-startup -P modelo3d/renderizar.py -- morgana 3 16
  python3 herramientas/zonas_morgana.py    # comprueba que están todas y escribe zonas.json
  ```
  El juego realista son más de 400 imágenes y cerca de una hora; la caricatura, 4 minutos. Un solo Blender a la vez (no lo
  pauses con STOP: el script que lo lanzó cree que falló) y con
  4 hilos: el portátil ha sufrido reinicios. Mejor en otra carpeta, y cambiarla al final.
- Sin `zonas.json`, o con `"modelo_3d": false`, la gata se dibuja por código
  (`dibujar_gato`), como el mediano. No borres ese dibujo.
- Cada lado tiene su imagen, porque las manchas no se reflejan. `marcas_morgana()` pone
  los arañazos donde están las zarpas del modelo: si cambias `zarpa()`, cambia las dos.
- `SUBE_3D` sube las poses cuyas patas quedarían por debajo del suelo.
- El dueño tiene el gatito desactivado en su PC (19 dic 2026). El `config.json` del
  repositorio lo trae activado: no copies uno sobre el otro.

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
