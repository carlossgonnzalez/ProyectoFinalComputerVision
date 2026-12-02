"""Lectura de cámara, tarjetas y mano. Solo OpenCV y NumPy."""
import sys
from pathlib import Path
from zipfile import BadZipFile

import cv2
import numpy as np


TARJETAS = ("rojo_circulo", "verde_triangulo", "azul_cuadrado", "amarillo_pentagono")
NOMBRES = ("Rojo: circulo", "Verde: triangulo", "Azul: cuadrado", "Amarillo: pentagono")
COLORES = ((35, 40, 220), (40, 175, 40), (210, 75, 30), (20, 210, 240))  # BGR


def abrir_camara(indice=0, width=640, height=480):
    cap = cv2.VideoCapture(indice, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError("No se ha podido abrir la camara.")
    
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return cap


class CorreccionCamara:
    #aplica la calibracion
    def __init__(self, archivo):
        if not Path(archivo).is_file():
            raise RuntimeError("Falta la calibracion. Ejecuta primero: python src/calibrar_camara.py")
        try:
            with np.load(archivo, allow_pickle=False) as datos:
                self.K = np.asarray(datos["intrinsics"], dtype=np.float64)
                self.dist = np.asarray(datos["dist_coeffs"], dtype=np.float64)
                self.size = tuple(int(x) for x in datos["image_size"])
            if (self.K.shape != (3, 3) or len(self.size) != 2 or min(self.size) <= 0 or self.dist.size not in (4, 5, 8, 12, 14) or not np.isfinite(self.K).all() or not np.isfinite(self.dist).all() or self.K[0, 0] <= 0 or self.K[1, 1] <= 0): 
                #comprueba que todos los datos obtenido en calibracion sean correctos
                raise ValueError("parametros no validos")
        except (OSError, ValueError, KeyError, EOFError, BadZipFile) as error:
            raise RuntimeError("La calibracion no es valida. Ejecuta: python src/calibrar_camara.py") from error
        self.actual_size = None

    def aplicar(self, frame):
        size = (frame.shape[1], frame.shape[0])
        if size != self.actual_size:
            sx, sy = size[0] / self.size[0], size[1] / self.size[1]
            if abs(sx / sy - 1) > 0.02:
                raise RuntimeError("La resolucion tiene otra proporcion. Recalibra con esta webcam.")
            K = self.K.copy()
            K[0, :] *= sx
            K[1, :] *= sy
            self.map1, self.map2 = cv2.initUndistortRectifyMap(K, self.dist, None, K, size, cv2.CV_16SC2)
            self.actual_size = size
        return cv2.remap(frame, self.map1, self.map2, cv2.INTER_LINEAR)


def detectar_tarjeta(roi, etapas=None):
    blur = cv2.GaussianBlur(roi, (5, 5), 0)
    hsv = cv2.cvtColor(blur, cv2.COLOR_BGR2HSV)
    if etapas is not None:
        etapas.update({"01_suavizado": blur, "02_H": hsv[:, :, 0],
                       "03_S": hsv[:, :, 1], "04_V": hsv[:, :, 2]})
    rangos = (
        [((0, 95, 65), (10, 255, 255)), ((170, 95, 65), (179, 255, 255))],
        [((38, 70, 55), (85, 255, 255))],
        [((95, 90, 50), (135, 255, 255))],
        [((18, 95, 90), (36, 255, 255))],
    )
    candidatos, presente = [], False
    union = np.zeros(roi.shape[:2], np.uint8)
    minimo = max(450, roi.shape[0] * roi.shape[1] * 0.012)
    for i, intervalos in enumerate(rangos):
        mask = np.zeros(roi.shape[:2], np.uint8)
        for bajo, alto in intervalos:
            mask = cv2.bitwise_or(mask, cv2.inRange(hsv, bajo, alto))
        if etapas is not None:
            etapas[f"05_color_{i + 1}_umbral"] = mask
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        if etapas is not None:
            etapas[f"06_color_{i + 1}_apertura"] = mask
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        if etapas is not None:
            etapas[f"07_color_{i + 1}_cierre"] = mask
        union = cv2.bitwise_or(union, mask)
        contornos, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contornos:
            area = cv2.contourArea(cnt)
            if area < minimo:
                continue
            presente = True
            x, y, w, h = cv2.boundingRect(cnt)
            if x <= 1 or y <= 1 or x + w >= roi.shape[1] - 1 or y + h >= roi.shape[0] - 1:
                continue
            p = cv2.arcLength(cnt, True)
            aprox = cv2.approxPolyDP(cnt, 0.025 * p, True)
            vertices = len(aprox)
            circularidad = 4 * np.pi * area / max(p * p, 1)
            rect = cv2.minAreaRect(cnt)[1]
            proporcion = min(rect) / max(max(rect), 1)
            forma_ok = ((i == 0 and vertices >= 6 and circularidad > 0.76) or (i == 1 and vertices == 3 and cv2.isContourConvex(aprox)) or (i == 2 and vertices == 4 and proporcion > 0.72 and cv2.isContourConvex(aprox)) or (i == 3 and vertices == 5 and cv2.isContourConvex(aprox)))
            if forma_ok:
                candidatos.append((TARJETAS[i], (x, y, w, h), cnt))
    if etapas is not None:
        etapas["08_union_colores"] = union
    #mostrar una sola tarjeta cada vez, una figura incompleta no cuenta como retirada
    if len(candidatos) != 1:
        return None, None, None, union, presente
    valor, caja, cnt = candidatos[0]
    return valor, caja, cnt, union, presente


def contar_dedos(contorno, mask):
    #busca puntas del contorno alejadas de la palma, descarta la muñeca
    distancia = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    _, radio, _, centro = cv2.minMaxLoc(distancia)
    if radio < 9 or len(contorno) < 20:
        return None, [], centro, radio
    puntos = contorno[:, 0, :].astype(np.float64)
    hull = cv2.convexHull(contorno, returnPoints=False)
    paso = max(8, int(0.8 * radio))
    candidatos = []
    for indice in hull[:, 0]:
        punta = puntos[indice]
        if np.linalg.norm(punta - centro) < 1.65 * radio or punta[1] > centro[1] + 0.45 * radio:
            continue
        a = puntos[(indice - paso) % len(puntos)] - punta
        b = puntos[(indice + paso) % len(puntos)] - punta
        coseno = np.dot(a, b) / max(np.linalg.norm(a) * np.linalg.norm(b), 1e-9)
        angulo = np.degrees(np.arccos(np.clip(coseno, -1, 1)))
        if angulo < 80:
            candidatos.append(tuple(int(v) for v in punta))
    candidatos.sort(key=lambda p: np.linalg.norm(np.array(p) - centro), reverse=True)
    puntas = []
    for p in candidatos:
        if all(np.linalg.norm(np.array(p) - q) > 0.7 * radio for q in puntas):
            puntas.append(p)
    if len(puntas) > 5:
        return None, puntas, centro, radio
    return len(puntas), puntas, centro, radio


def detectar_mano(roi, fondo, umbral=25, etapas=None):
    blur = cv2.GaussianBlur(roi, (5, 5), 0)
    fondo_blur = cv2.GaussianBlur(fondo, (5, 5), 0)
    diff = cv2.absdiff(blur, fondo_blur)
    gris = np.max(diff, axis=2).astype(np.uint8)
    _, mask = cv2.threshold(gris, umbral, 255, cv2.THRESH_BINARY)
    if etapas is not None:
        etapas.update({"01_roi_suavizada": blur, "02_fondo_suavizado": fondo_blur,
                       "03_diferencia": diff, "04_max_canales": gris, "05_umbral": mask})
    mask = cv2.medianBlur(mask, 5)
    if etapas is not None:
        etapas["06_mediana"] = mask
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    if etapas is not None:
        etapas["07_apertura"] = mask
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    if etapas is not None:
        etapas["08_cierre"] = mask
    presente = cv2.countNonZero(mask) > max(200, mask.size * 0.006)
    contornos, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    resultado = dict(valor=None, presente=presente, mask=mask, contorno=None,
                     caja=None, puntas=[], centro=None, radio=0)
    if not contornos:
        return resultado
    cnt = max(contornos, key=cv2.contourArea)
    area = cv2.contourArea(cnt)
    if area < max(800, mask.size * 0.015) or area > mask.size * 0.80:
        return resultado
    x, y, w, h = cv2.boundingRect(cnt)
    resultado.update(contorno=cnt, caja=(x, y, w, h))
    #la muñeca puede entrar por abajo, los dedos y los laterales deben caber enteros
    if x <= 2 or y <= 2 or x + w >= roi.shape[1] - 2:
        return resultado
    limpia = np.zeros_like(mask)
    cv2.drawContours(limpia, [cnt], -1, 255, -1)
    if etapas is not None:
        etapas["09_mano_aislada"] = limpia
        distancia = cv2.distanceTransform(limpia, cv2.DIST_L2, 5)
        etapas["10_distancia_palma"] = cv2.normalize(distancia, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    valor, puntas, centro, radio = contar_dedos(cnt, limpia)
    resultado.update(valor=valor, puntas=puntas, centro=centro, radio=radio, mask=limpia)
    return resultado


class SeguimientoMano:
    def __init__(self):
        self.reset()

    def reset(self):
        self.kf = None
        self.anterior = None
        self.vista = None

    def actualizar(self, caja, ahora):
        if caja is None and (self.kf is None or ahora - self.vista > 0.25):
            self.reset()
            return None
        if self.kf is None:
            x, y, w, h = caja
            self.kf = cv2.KalmanFilter(4, 2)
            self.kf.measurementMatrix = np.float32([[1, 0, 0, 0], [0, 1, 0, 0]])
            self.kf.processNoiseCov = np.eye(4, dtype=np.float32) * 0.2
            self.kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 4
            self.kf.errorCovPost = np.eye(4, dtype=np.float32) * 10
            self.kf.statePost = np.float32([[x + w/2], [y + h/2], [0], [0]])
            self.tamano = (w, h)
            self.anterior = self.vista = ahora
        dt = max(0.001, min(ahora - self.anterior, 0.25))
        self.kf.transitionMatrix = np.float32([[1, 0, dt, 0], [0, 1, 0, dt],[0, 0, 1, 0], [0, 0, 0, 1]])
        estado = self.kf.predict()
        if caja is not None:
            x, y, w, h = caja
            estado = self.kf.correct(np.float32([[x + w/2], [y + h/2]]))
            self.tamano = (w, h)
            self.vista = ahora
        self.anterior = ahora
        w, h = self.tamano
        return (int(estado[0, 0] - w/2), int(estado[1, 0] - h/2), w, h)
