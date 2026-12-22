"""Reloj lógico de Lamport por instancia (Sección 4.1 del documento de diseño).

- Antes de cada evento local: L = L + 1.
- Al recibir un mensaje con sello T: L = max(L, T) + 1.
El orden total se obtiene desempatando con el identificador de instancia ins-.
"""

from app.events.ids import new_id

# Cada proceso recibe un ins- nuevo al arrancar; nunca se reutiliza.
INSTANCE_ID = new_id("ins")


class LamportClock:
    def __init__(self) -> None:
        self._value = 0

    @property
    def value(self) -> int:
        return self._value

    def tick(self) -> int:
        self._value += 1
        return self._value

    def observe(self, remote: int) -> int:
        self._value = max(self._value, int(remote)) + 1
        return self._value

    def restore(self, last_value: int | None) -> None:
        """Continúa desde el último sello persistido tras un reinicio."""
        self._value = max(self._value, int(last_value or 0))


clock = LamportClock()
