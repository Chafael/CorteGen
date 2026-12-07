"""Ejecución en segundo plano con cancelación cooperativa, sin llamadas a Streamlit."""

from threading import Event, Lock, Thread

from cortegen.planificacion.evolucion import ejecutar_ag


class TrabajoAG:
    def __init__(self, escenario, config, pesos, firma):
        self.firma = firma
        self.generaciones = config.generaciones
        self._cancelar = Event()
        self._terminado = Event()
        self._lock = Lock()
        self._generacion = -1
        self._resultado = None
        self._error = None
        self._hilo = Thread(target=self._ejecutar, args=(escenario, config, pesos), daemon=True)

    def iniciar(self):
        self._hilo.start()
        return self

    def cancelar(self):
        self._cancelar.set()

    def _progreso(self, generacion, total):
        with self._lock:
            self._generacion = generacion

    def _ejecutar(self, escenario, config, pesos):
        try:
            resultado = ejecutar_ag(
                escenario,
                config,
                al_avanzar=self._progreso,
                pesos_historial=pesos,
                debe_cancelar=self._cancelar.is_set,
            )
            with self._lock:
                self._resultado = resultado
        except Exception as exc:
            # El error se transmite a la UI; nunca se presenta una búsqueda fallida como resultado.
            with self._lock:
                self._error = str(exc)
        finally:
            self._terminado.set()

    def estado(self):
        with self._lock:
            return dict(
                terminado=self._terminado.is_set(),
                generacion=self._generacion,
                resultado=self._resultado,
                error=self._error,
                cancelacion_solicitada=self._cancelar.is_set(),
            )

    def esperar(self, timeout=None):
        """Sin dependencia de UI; útil para cierre y comprobación del trabajador."""
        return self._terminado.wait(timeout)
