# MindLoop

Juego de memoria con reconocimiento de gestos, desarrollado como proyecto final de **Visión por Ordenador I** en la Universidad Pontificia Comillas (ICAI).

El jugador memoriza una secuencia de números del **0 al 5** y la repite mostrando los dedos ante una webcam. El puño cerrado representa el 0. Cada ronda superada añade un número y el primer error termina la partida.

El proyecto utiliza Python y técnicas de visión por ordenador clásica con OpenCV: segmentación por color, análisis de contornos, sustracción de fondo y seguimiento mediante un filtro de Kalman.

## Funcionamiento

El sistema reconoce las tarjetas para desbloquear el juego y seleccionar la velocidad. Después captura el fondo, detecta la mano e interpreta los gestos para comprobar la secuencia del jugador.

### Diagrama de bloques

![Arquitectura de MindLoop](assets/diagrama_bloques.png)

### Procesado de imagen

Las tarjetas se reconocen por su color y forma. La mano se separa del fondo para contar los dedos levantados y seguir su posición.

![Etapas del procesado de tarjetas y mano](assets/procesado_imagen.png)

## Autores

- Nuria Bulaix Bargalló
- María Belén Cao Sánchez
- Carlos González López

## Instalación

Se necesita **Windows, Python 3.9 o superior y una webcam**. Desde la carpeta principal del proyecto, instala las dependencias:

```bash
python -m pip install -r requirements.txt
```

## Preparación de la cámara

Ejecuta estos comandos desde la carpeta principal:

```bash
# Comprobar la webcam y cerrar la ventana antes de continuar
python src/test.py

# Tomar fotografías del tablero: Espacio guarda y Q termina
python src/tomar_fotos.py

# Calcular y guardar la calibración
python src/calibrar_camara.py
```

Toma unas **12–15 fotografías** del tablero con distintas posiciones e inclinaciones. Se guardarán en `resultados/calibracion/`.

La configuración actual espera un tablero de **10 × 7 esquinas interiores** y cuadrados de **20 mm**. El patrón incluido en `materiales/patron_ajedrez.pdf` tiene 8 × 6 esquinas interiores: si lo utilizas, cambia `chessboard_shape` a `(8, 6)` en `src/calibrar_camara.py` y ajusta `lado_cuadrado` al tamaño real impreso.

La calibración genera `calibracion.npz` en la raíz. Este archivo depende de la cámara y no se incluye en el repositorio. Usa la misma webcam y resolución al calibrar y jugar.

## Cómo jugar

```bash
python src/jugar.py
```


1. Desbloquea el juego mostrando las tarjetas en este orden: **círculo rojo → triángulo verde → cuadrado azul → pentágono amarillo**. Mantén cada tarjeta quieta y retírala antes de mostrar la siguiente.
2. Muestra una tarjeta para elegir la velocidad: rojo (1,8 s), verde (1,2 s), azul (0,8 s) o amarillo (0,5 s) por número.
3. Deja vacío el recuadro de la mano y pulsa **B** para capturar el fondo.
4. Comprueba los gestos y pulsa **Enter** para empezar.
5. Repite la secuencia con los dedos. Mantén cada gesto estable y retira brevemente la mano entre respuestas, incluso si se repite el mismo número.

Las tarjetas para imprimir están en [materiales/tarjetas.pdf](materiales/tarjetas.pdf).

## Controles

| Tecla | Acción |
|---|---|
| Q / Esc | Salir |
| R | Volver al desbloqueo |
| B | Capturar el fondo después del desbloqueo |
| Enter | Empezar o volver a jugar |
| + / − | Ajustar el umbral de detección de la mano |
| S | Guardar capturas del procesado |
| V | Iniciar o detener la grabación |

## Estructura

```text
README.md           Descripción e instrucciones del proyecto
InformeProyectoFinalCV.pdf   Informe final del proyecto
requirements.txt    Dependencias de Python
.gitignore          Archivos excluidos de Git
src/                Código del juego y herramientas de cámara
materiales/         Tarjetas y patrón de calibración
assets/             Diagramas del sistema
```

## Limitaciones

Utiliza una cámara fija, iluminación estable y un fondo que contraste con la mano. Coloca la palma hacia la cámara, con los dedos hacia arriba y separados. Si cambia la iluminación o el fondo, vuelve a capturarlo con **B**. Al mostrar tarjetas desde una pantalla, ajusta el brillo para evitar reflejos y colores sobreexpuestos.

## Informe

El [informe final](InformeProyectoFinalCV.pdf) describe la metodología, la arquitectura del sistema y los resultados obtenidos.
