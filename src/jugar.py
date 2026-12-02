"""MindLoop: ejecutar con python src/jugar.py desde la carpeta del proyecto."""
import argparse
import json
from datetime import datetime
from pathlib import Path
import textwrap
import time

import cv2
import numpy as np

from motor import EntradaEstable, Juego
from vision import (COLORES, NOMBRES, TARJETAS, CorreccionCamara, abrir_camara, detectar_mano, detectar_tarjeta, SeguimientoMano)


RAIZ = Path(__file__).resolve().parents[1]
VENTANA = "MindLoop"
BLANCO = (237, 240, 245)
VERDE = (130, 230, 110)


def texto(img, s, x, y, tam=0.6, color=BLANCO, grosor=1):
    cv2.putText(img, str(s), (x, y), cv2.FONT_HERSHEY_SIMPLEX, tam, color, grosor, cv2.LINE_AA)


def centrado(img, s, y, tam=1.0, color=BLANCO):
    w = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, tam, 2)[0][0]
    texto(img, s, (img.shape[1] - w) // 2, y, tam, color, 2)


def dibujar(frame, juego, caja_roi, mask, valor, gate, fps, ahora, umbral, grabando, aviso):
    pantalla = np.full((660, 1020, 3), (24, 25, 31), np.uint8)
    texto(pantalla, "MINDLOOP", 25, 44, 1.05, VERDE, 2)
    texto(pantalla, f"FPS: {fps:.1f}" + ("   REC" if grabando else ""), 760, 42, 0.6)
    vista = frame.copy()
    x, y, w, h = caja_roi
    cv2.rectangle(vista, (x, y), (x + w, y + h), VERDE, 2)
    texto(vista, "UNA MANO" if juego.estado not in ("BLOQUEO", "VELOCIDAD") else "UNA TARJETA", x + 8, y + 23, 0.5, VERDE)
    if juego.estado in ("PREPARADO", "MOSTRAR", "ACIERTO"):
        vista[:] = (30, 32, 40)
        if juego.estado == "PREPARADO":
            centrado(vista, "Memoriza la secuencia", 210, 0.9)
            centrado(vista, f"Nivel {len(juego.secuencia)}", 270, 1.2, VERDE)
        elif juego.estado == "MOSTRAR":
            numero = juego.numero_visible(ahora)
            if numero is not None:
                centrado(vista, str(numero), 300, 5.0, VERDE)
        else:
            centrado(vista, "Secuencia correcta", 230, 1.1, VERDE)
    elif juego.estado == "FIN":
        cv2.rectangle(vista, (30, 145), (610, 335), (30, 32, 40), -1)
        centrado(vista, "Fin de la partida", 200, 1.05)
        centrado(vista, f"Ultimo nivel completado: {juego.completado}", 252, 0.8, VERDE)
        centrado(vista, "ENTER para volver a jugar", 300, 0.65)
    pantalla[76:556, :640] = vista
    px = 665
    titulos = dict(BLOQUEO="Desbloqueo", VELOCIDAD="Elige velocidad", FONDO="Captura del fondo",
                   PRUEBA="Comprueba los gestos", PREPARADO="Preparate", MOSTRAR="Memoriza",
                   RESPONDER="Tu turno", ACIERTO="Bien hecho", FIN="Resultado")
    texto(pantalla, titulos[juego.estado], px, 100, 0.7, VERDE, 2)
    yy = 137
    if juego.estado in ("BLOQUEO", "VELOCIDAD"):
        for i, nombre in enumerate(NOMBRES):
            etiqueta = f"{i + 1}. {nombre}"
            if juego.estado == "VELOCIDAD":
                etiqueta = f"{(1.8, 1.2, 0.8, 0.5)[i]:.1f} s - {nombre}"
            texto(pantalla, etiqueta, px, yy, 0.44, COLORES[i])
            yy += 32
        if juego.estado == "BLOQUEO":
            texto(pantalla, f"Tarjetas correctas: {len(juego.intento)} / 4", px, yy + 8, 0.5)
        yy += 43
        lineas = [juego.mensaje, "Manten cada tarjeta 0.7 s.", "Retirala durante medio segundo."]
    elif juego.estado == "FONDO":
        lineas = ["Deja el recuadro vacio.", "Camara fija y fondo liso.",
                  "Pulsa B. Tras 2 segundos se guardara el fondo."]
    elif juego.estado == "PRUEBA":
        lineas = ["Prueba los gestos del 0 al 5.", "Palma hacia la camara; dedos hacia arriba y separados.",
                  "0 = puno; 1 = indice; 2 = indice y corazon.",
                  "Cuando los lea bien, pulsa ENTER para jugar."]
    elif juego.estado == "RESPONDER":
        lineas = [f"Nivel {len(juego.secuencia)}", f"Respuestas: {juego.posicion} / {len(juego.secuencia)}",
                  juego.mensaje, "Manten el gesto 0.7 s."]
    elif juego.estado == "FIN":
        lineas = [f"Nivel completado: {juego.completado}", juego.mensaje, "ENTER: nueva partida."]
    else:
        lineas = [f"Nivel {len(juego.secuencia)}", f"Tiempo por numero: {juego.segundos:.1f} s"]
    for linea in lineas:
        for fragmento in textwrap.wrap(linea, width=38):
            texto(pantalla, fragmento, px, yy, 0.48)
            yy += 24
        yy += 8
    if juego.estado in ("PRUEBA", "RESPONDER"):
        etiqueta = "?" if valor is None else str(valor)
        texto(pantalla, f"Detectado: {etiqueta}", 18, 595, 0.7, VERDE, 2)
        texto(pantalla, "Manten el gesto" if gate.armada else "Retira la mano del recuadro", 240, 592, 0.55)
        cv2.rectangle(pantalla, (18, 613), (620, 626), (70, 70, 75), -1)
        if gate.progreso > 0:
            cv2.rectangle(pantalla, (18, 613), (18 + int(602 * gate.progreso), 626), VERDE, -1)
    if mask is not None and juego.estado in ("PRUEBA", "RESPONDER", "FONDO"):
        mini = cv2.resize(mask, (170, 122), interpolation=cv2.INTER_NEAREST)
        pantalla[420:542, 824:994] = cv2.cvtColor(mini, cv2.COLOR_GRAY2BGR)
        texto(pantalla, "Mascara", 824, 410, 0.4)
    texto(pantalla, "Q salir | R reiniciar | B fondo | +/- umbral | S captura | V grabar", 16, 649, 0.43)
    texto(pantalla, f"Umbral: {umbral}", 665, 587, 0.48)
    if aviso:
        for i, linea in enumerate(textwrap.wrap(aviso, 40)[:2]):
            texto(pantalla, linea, 665, 611 + i * 21, 0.40, (100, 210, 255))
    return pantalla


def guardar_captura(raw, corregido, roi, fondo, mask, pantalla, umbral=25, modo="mano"):
    carpeta = RAIZ / "resultados" / datetime.now().strftime("captura_%Y%m%d_%H%M%S_%f")
    carpeta.mkdir(parents=True, exist_ok=True)
    imagenes = {"01_camara.png": raw, "02_corregida.png": corregido, "03_roi.png": roi,
                "06_salida.png": pantalla}
    etapas = {}
    if modo == "tarjeta":
        detectar_tarjeta(roi, etapas=etapas)
    if fondo is not None and fondo.shape == roi.shape:
        imagenes["04_fondo.png"] = fondo
        if modo == "mano":
            detectar_mano(roi, fondo, umbral, etapas=etapas)
    if mask is not None:
        imagenes["05_mascara.png"] = mask
    for nombre, imagen in imagenes.items():
        if not cv2.imwrite(str(carpeta / nombre), imagen):
            raise OSError("No se ha podido guardar " + nombre)
    if etapas:
        (carpeta / "etapas").mkdir()
        for nombre, imagen in etapas.items():
            if not cv2.imwrite(str(carpeta / "etapas" / (nombre + ".png")), imagen):
                raise OSError("No se pudo guardar la etapa " + nombre)
    (carpeta / "captura.json").write_text(json.dumps(
        dict(modo=modo, umbral_mano=umbral, etapas=sorted(etapas)), indent=2
    ), encoding="utf-8")
    return carpeta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camara", type=int, default=0)
    parser.add_argument("--calibracion", type=Path, default=RAIZ / "calibracion.npz")
    parser.add_argument("--sin-calibrar", action="store_true", help="Solo diagnostico; no cumple la entrega")
    args = parser.parse_args()
    correccion = None if args.sin_calibrar else CorreccionCamara(args.calibracion)
    if args.sin_calibrar:
        print("Modo de diagnostico SIN correccion. Calibra la webcam antes de la entrega.")
    juego, gate = Juego(), EntradaEstable()
    tracker = SeguimientoMano()
    cap = abrir_camara(args.camara)
    writer = None
    fondo, capturas_fondo, capturar_desde = None, [], None
    umbral, fps, ultimo = 25, 0.0, None
    aviso, aviso_hasta = "", 0.0
    anterior = juego.estado
    try:
        cv2.namedWindow(VENTANA, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(VENTANA, 1020, 660)
        while True:
            ok, raw = cap.read()
            if not ok or raw is None:
                raise RuntimeError("La webcam ha dejado de enviar imagenes. Comprueba la conexion.")
            ahora = time.monotonic()
            if ultimo is not None:
                instantaneo = 1 / max(ahora - ultimo, 1e-6)
                fps = instantaneo if fps == 0 else 0.9 * fps + 0.1 * instantaneo
            ultimo = ahora
            corregido = correccion.aplicar(raw) if correccion is not None else raw.copy()
            frame = cv2.resize(cv2.flip(corregido, 1), (640, 480))
            juego.avanzar(ahora)
            if juego.estado != anterior:
                gate.reset()
                tracker.reset()
                anterior = juego.estado
            caja_roi = (80, 40, 480, 400) if juego.estado in ("BLOQUEO", "VELOCIDAD") else (270, 30, 350, 430)
            modo = "tarjeta" if juego.estado in ("BLOQUEO", "VELOCIDAD") else "mano"
            x, y, w, h = caja_roi
            roi = frame[y:y + h, x:x + w].copy()
            mask, valor = None, None
            if juego.estado in ("BLOQUEO", "VELOCIDAD"):
                valor, caja, cnt, mask, presente = detectar_tarjeta(roi)
                if caja is not None:
                    a, b, c, d = caja
                    cv2.rectangle(frame, (x + a, y + b), (x + a + c, y + b + d), VERDE, 2)
                    texto(frame, valor, x + a, max(18, y + b - 8), 0.5, VERDE)
                evento = gate.actualizar(valor, presente, ahora)
                if evento is not None:
                    juego.tarjeta(evento, ahora)
            elif juego.estado == "FONDO":
                if capturar_desde is not None:
                    faltan = capturar_desde - ahora
                    if faltan > 0:
                        texto(frame, f"Fondo en {faltan:.1f} s", 15, 460, 0.6, VERDE)
                    else:
                        capturas_fondo.append(roi)
                        if len(capturas_fondo) >= 20:
                            fondo = np.median(np.stack(capturas_fondo), axis=0).astype(np.uint8)
                            capturas_fondo, capturar_desde = [], None
                            juego.estado = "PRUEBA"
            elif juego.estado in ("PRUEBA", "RESPONDER") and fondo is not None:
                mano = detectar_mano(roi, fondo, umbral)
                mask, valor = mano["mask"], mano["valor"]
                caja = tracker.actualizar(mano["caja"], ahora)
                if caja is not None:
                    a, b, c, d = caja
                    color = VERDE if mano["caja"] is not None else (40, 210, 255)
                    cv2.rectangle(frame, (x + a, y + b), (x + a + c, y + b + d), color, 2)
                if mano["contorno"] is not None:
                    cv2.drawContours(frame[y:y + h, x:x + w], [mano["contorno"]], -1, (50, 210, 255), 1)
                if mano["centro"] is not None:
                    a, b = mano["centro"]
                    cv2.circle(frame, (x + a, y + b), int(mano["radio"]), (210, 170, 30), 1)
                for a, b in mano["puntas"]:
                    cv2.circle(frame, (x + a, y + b), 6, (40, 60, 255), -1)
                evento = gate.actualizar(valor, mano["presente"], ahora)
                if evento is not None and juego.estado == "RESPONDER":
                    juego.responder(evento, ahora)
            pantalla = dibujar(frame, juego, caja_roi, mask, valor, gate, fps, ahora,
                               umbral, writer is not None, aviso if ahora < aviso_hasta else "")
            if correccion is None:
                texto(pantalla, "SIN CALIBRAR", 300, 42, 0.65, (80, 160, 255), 2)
            cv2.imshow(VENTANA, pantalla)
            if writer is not None:
                writer.write(pantalla)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27) or cv2.getWindowProperty(VENTANA, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key == ord("r"):
                juego, gate = Juego(), EntradaEstable()
                fondo, capturas_fondo, capturar_desde = None, [], None
            elif key == ord("b") and juego.estado not in ("BLOQUEO", "VELOCIDAD"):
                juego.estado, capturas_fondo, capturar_desde = "FONDO", [], ahora + 2.0
            elif key in (10, 13) and juego.estado in ("PRUEBA", "FIN") and fondo is not None:
                juego.empezar(ahora)
            elif key in (ord("+"), ord("=")):
                umbral = min(100, umbral + 2)
            elif key == ord("-"):
                umbral = max(5, umbral - 2)
            elif key == ord("s"):
                carpeta = guardar_captura(raw, corregido, roi, fondo, mask, pantalla, umbral, modo)
                aviso, aviso_hasta = "Captura guardada en resultados.", ahora + 3
                print("Captura:", carpeta)
            elif key == ord("v"):
                if writer is not None:
                    writer.release()
                    writer = None
                    aviso = "Video guardado en resultados."
                else:
                    (RAIZ / "resultados").mkdir(exist_ok=True)
                    ruta = RAIZ / "resultados" / datetime.now().strftime("partida_%Y%m%d_%H%M%S.avi")
                    writer = cv2.VideoWriter(str(ruta), cv2.VideoWriter_fourcc(*"MJPG"),
                                             max(5.0, min(fps or 25.0, 60.0)), (1020, 660))
                    if not writer.isOpened():
                        writer.release()
                        writer = None
                        aviso = "No se pudo abrir la grabacion de video."
                    else:
                        aviso = "Grabando. Pulsa V para terminar."
                        print("Grabacion:", ruta)
                aviso_hasta = ahora + 3
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, cv2.error) as error:
        print("No se pudo continuar:", error)
        raise SystemExit(1)
