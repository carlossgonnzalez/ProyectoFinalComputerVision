"""Controla las reglas y el desarrollo del juego. 
Recibe los resultados de vision.py y decide qué hacer con ellos."""

import random
from vision import TARJETAS


class EntradaEstable:
    def __init__(self, duracion=0.7, retirada=0.4):
        self.duracion = duracion
        self.retirada = retirada
        self.reset()

    def reset(self):
        self.armada = False
        self.ausente_desde = None
        self.candidato = None
        self.desde = None
        self.frames = 0
        self.progreso = 0.0

    def actualizar(self, valor, presente, ahora):
        self.progreso = 0.0
        if not presente:
            if self.ausente_desde is None:
                self.ausente_desde = ahora
            if ahora - self.ausente_desde >= self.retirada:
                self.armada = True
            self.candidato, self.desde, self.frames = None, None, 0
            return None
        self.ausente_desde = None
        if not self.armada or valor is None:
            self.candidato, self.desde, self.frames = None, None, 0
            return None
        if valor != self.candidato:
            self.candidato, self.desde, self.frames = valor, ahora, 1
        else:
            self.frames += 1
        self.progreso = min(1.0, (ahora - self.desde) / self.duracion)
        if self.progreso >= 1 and self.frames >= 5:
            self.armada = False
            self.candidato = None
            self.progreso = 0.0
            return valor
        return None


class Juego:
    def __init__(self, rng=None):
        self.rng = rng if rng is not None else random.Random()
        self.estado = "BLOQUEO"
        self.clave = list(TARJETAS)
        self.intento = []
        self.secuencia = []
        self.completado = 0
        self.posicion = 0
        self.segundos = 1.2
        self.desde = 0.0
        self.mensaje = "Muestra las cuatro tarjetas en orden."

    def tarjeta(self, valor, ahora):
        if self.estado == "BLOQUEO":
            self.intento.append(valor)
            if valor != self.clave[len(self.intento) - 1]:
                self.intento.clear()
                self.mensaje = "Orden incorrecto. Empieza otra vez por rojo."
            elif len(self.intento) == len(self.clave):
                self.estado = "VELOCIDAD"
                self.mensaje = "Sistema desbloqueado. Elige una velocidad con una tarjeta."
            else:
                self.mensaje = "Tarjeta correcta. Retirala antes de la siguiente."
        elif self.estado == "VELOCIDAD":
            self.segundos = dict(zip(TARJETAS, (1.8, 1.2, 0.8, 0.5)))[valor]
            self.estado, self.desde = "FONDO", ahora
            self.mensaje = "Retira tarjetas y manos del recuadro."

    def empezar(self, ahora):
        self.secuencia = []
        self.completado = 0
        self.nueva_ronda(ahora)

    def nueva_ronda(self, ahora):
        self.secuencia.append(self.rng.randint(0, 5))
        self.posicion = 0
        self.estado, self.desde = "PREPARADO", ahora

    def avanzar(self, ahora):
        if self.estado == "PREPARADO" and ahora - self.desde >= 1.5:
            self.estado, self.desde = "MOSTRAR", ahora
        elif self.estado == "MOSTRAR":
            if ahora - self.desde >= len(self.secuencia) * (self.segundos + 0.35):
                self.estado, self.desde = "RESPONDER", ahora
                self.mensaje = "Tu turno. Retira la mano entre numeros."
        elif self.estado == "ACIERTO" and ahora - self.desde >= 1.2:
            self.nueva_ronda(ahora)

    def numero_visible(self, ahora):
        if self.estado != "MOSTRAR":
            return None
        t = max(0.0, ahora - self.desde)
        paso = self.segundos + 0.35
        indice = int(t / paso)
        if indice < len(self.secuencia) and t % paso < self.segundos:
            return self.secuencia[indice]
        return None

    def responder(self, valor, ahora):
        if self.estado != "RESPONDER":
            return
        esperado = self.secuencia[self.posicion]
        if valor != esperado:
            self.estado = "FIN"
            self.mensaje = f"Detectado {valor}; correspondia {esperado}."
            return
        self.posicion += 1
        self.mensaje = "Correcto. Retira la mano."
        if self.posicion == len(self.secuencia):
            self.completado = len(self.secuencia)
            self.estado, self.desde = "ACIERTO", ahora
