"""Lógica de conteo por cruce de línea (pura, sin dependencias de video).

``ContadorLineas`` recibe la posición del centroide de cada objeto a lo largo
del tiempo y decide cuándo hubo una "Entrada" o una "Salida". Se le pasa un
identificador estable (el ``persona_global_id`` de la re-identificación), de
modo que la misma persona no se cuenta como IDs distintos.

Un ``cooldown`` evita recontar a la misma persona por temblores del tracker o
por quedarse parada sobre la línea.
"""


class ContadorLineas:
    def __init__(self, orientacion="horizontal", margen=40, cooldown_seg=5.0):
        self.orientacion = orientacion
        self.margen = margen
        self.cooldown = cooldown_seg
        self.linea = None            # coordenada de la línea (px)
        self.entradas = 0
        self.salidas = 0
        self._lado = {}              # id -> último lado confirmado ("antes"/"despues")
        self._ultimo_conteo = {}     # id -> (tipo, t)

    def configurar_linea(self, ancho, alto, posicion_relativa=0.5):
        if self.orientacion == "vertical":
            self.linea = int(ancho * posicion_relativa)
        else:
            self.linea = int(alto * posicion_relativa)
        return self.linea

    def _coord(self, cx, cy):
        return cx if self.orientacion == "vertical" else cy

    def _lado_de(self, coord):
        """Lado confirmado de la línea con histéresis (None = banda muerta).

        'antes' = arriba (horizontal) / izquierda (vertical).
        'despues' = abajo / derecha. Mientras el centroide está dentro de la
        banda [linea±margen] no se confirma cambio, lo que filtra el temblor.
        """
        if coord < self.linea - self.margen:
            return "antes"
        if coord > self.linea + self.margen:
            return "despues"
        return None

    def actualizar(self, obj_id, cx, cy, t=0.0):
        """Procesa una nueva posición. Devuelve 'Entrada', 'Salida' o None.

        Cuenta por cambio de LADO confirmado de la línea (no por salto en un
        solo frame), así funciona aunque la persona avance lento.
        """
        if self.linea is None:
            return None

        lado = self._lado_de(self._coord(cx, cy))
        if lado is None:
            return None  # dentro de la banda: sin cambio confirmado

        lado_prev = self._lado.get(obj_id)
        self._lado[obj_id] = lado
        if lado_prev is None or lado == lado_prev:
            return None  # primera observación o sigue del mismo lado

        evento = "Entrada" if (lado_prev == "antes" and lado == "despues") else "Salida"

        # Cooldown (debounce): tras contar a esta persona, se ignora cualquier
        # nuevo cruce suyo durante 'cooldown' segundos. Evita recuentos por
        # oscilar sobre la línea aunque cambie de lado varias veces seguidas.
        ultimo = self._ultimo_conteo.get(obj_id)
        if ultimo is not None and (t - ultimo[1]) < self.cooldown:
            return None

        self._ultimo_conteo[obj_id] = (evento, t)
        if evento == "Entrada":
            self.entradas += 1
        else:
            self.salidas += 1
        return evento

    @property
    def aforo(self):
        """Personas actualmente dentro (entradas - salidas, nunca negativo)."""
        return max(0, self.entradas - self.salidas)
