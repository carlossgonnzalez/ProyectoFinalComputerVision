import cv2
import os
import time
from vision import abrir_camara

camara = 0  # Pon 1 si esa es la webcam que utilizas en el juego.
os.makedirs("resultados/calibracion", exist_ok=True)
cap = abrir_camara(camara)
numero = 0
print("ESPACIO: guardar foto | Q: salir. Toma unas 12 fotos del tablero en posiciones distintas.")

try:
    while True:
        ret, img = cap.read()
        if not ret or img is None:
            raise RuntimeError("No se reciben imágenes de la webcam.")
        cv2.imshow("Tomar fotos - ESPACIO guardar - Q salir", img)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27) or cv2.getWindowProperty(
                "Tomar fotos - ESPACIO guardar - Q salir", cv2.WND_PROP_VISIBLE) < 1:
            break
        if key == 32:
            filename = f"resultados/calibracion/foto_{time.time_ns()}.png"
            if not cv2.imwrite(filename, img):
                raise OSError("No se ha podido guardar la foto.")
            numero += 1
            print("Fotos guardadas en esta sesión:", numero)
finally:
    cap.release()
    cv2.destroyAllWindows()
