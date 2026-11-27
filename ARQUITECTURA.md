# Implementación

## Componentes

- `app.py`: HTTP local, clave efímera, cookie HttpOnly/SameSite=Strict, CSRF, validación exacta de Host y Origin, CSP y respaldo SQLite online. Un bloqueo de archivo evita dos servidores sobre la misma base.
- `market.py`: lista cerrada de rutas públicas GET a hosts oficiales MEXC. No hay método para enviar órdenes al exchange. Normaliza especificaciones, cotizaciones y velas.
- `engine.py`: recopilación, motor de reglas/neural, límites, contabilidad y persistencia. SQLite WAL con `synchronous=FULL`; bloqueo de hilo y transacciones para estados y eventos. Las decisiones y ejecuciones no se repiten al restaurar una vela ya procesada.
- `research.py`: variables causales, red MLP implementada con Python estándar, entrenamiento reproducible y backtest con costes.
- `static/`: interfaz propia oscura, sin bibliotecas externas, fuentes remotas, CDN ni telemetría.
- `test_lab.py`: pruebas deterministas con datos sintéticos **exclusivamente en bases temporales**. No se incorporan datos sintéticos a la base entregada.

## Flujo operativo

Consulta pública → validar especificaciones/velas/libro → guardar timestamps/procedencia → variables de las últimas 21 velas consecutivas cerradas → regla o modelo seleccionado → registrar predicción/señal → controles/riesgo/contabilidad → decisión aceptada/descartada → orden local → ejecución local → reservar fondos → salidas observadas → PnL y liberación de fondos.

Cada cambio operativo se guarda con su orden y ejecución dentro de una transacción. Las órdenes son registros locales ejecutados inmediatamente en el simulador; no se finge una cola de órdenes en el exchange. Una barra puede generar como máximo una decisión por mercado/par. La gestión de posiciones se revisa en cada nueva consulta, aunque no haya otra barra.

Los cierres son explícitos o por stop, objetivo, tiempo, cambio de señal. Un error de datos bloquea entradas globalmente, pero no impide gestionar salidas de otras fuentes que sí tienen una cotización válida. Una pausa manual se guarda y no puede ser revocada por inicio automático.

Invariante de contabilidad: suma de saldos libres + margen reservado = capital inicial + resultado neto de posiciones cerradas − comisiones de entrada de posiciones abiertas. Patrimonio añade PnL flotante, sin anticipar comisión de salida. Si hay inconsistencia o saldo negativo, se bloquean entradas.

## Datos y procedencia

`candles` usa clave única `(mercado, base, inicio de vela)`, fecha de recepción y origen. Se guardan solamente velas cerradas. `historical_download`, `historical_bootstrap`, `historical_catchup` y `observation` son distintos. Una vela recuperada más de dos minutos después de comenzar no se etiqueta como observación actual. La primera procedencia se conserva al encontrar duplicados.

`quotes` conserva cada recepción del libro con su respuesta original. Spot bookTicker carece de fecha de mercado: el campo es nulo, no se sustituye por la hora local. Futuros conserva el timestamp del proveedor y la recepción. Las velas contienen su propia fecha de mercado. `events` conserva controles, errores, huecos, variables, señales/predicciones, decisiones, órdenes y ejecuciones.

Los huecos históricos se cuentan y las ventanas discontinuas no producen variables. No se interpola. El servidor recupera cotizaciones después de reconectar y no reconstruye ficticiamente salidas dentro de un hueco.

## Modelo

Entradas: retornos logarítmicos de 1, 5 y 20 minutos, desviación estándar de retornos de 20 minutos, rango relativo de la última vela y volumen relativo al promedio de las 20 anteriores. Etiqueta: cierre dentro de cinco minutos mayor que cierre actual. Se excluyen muestras con huecos o etiquetas aún desconocidas.

Red clásica 6→8→1 y opción multicapa 6→16→8→1, tanh en capa oculta y sigmoide final. Semilla 42, aprendizaje 0,015, regularización L2 0,001, 35 épocas como máximo. Medias/desviaciones solo sobre entrenamiento; entrada estandarizada acotada a ±8. Se elige época por log-loss de validación. Existe calibración opcional por versión con periodos separados, descrita en CALIBRACION.md; ninguna transformación debe aprender del bloque reservado de prueba.

División cronológica aproximadamente 60/20/20, con purga de las etiquetas que cruzan los límites. Métricas: accuracy, precisión, recall, balanced accuracy, Brier y log-loss. Referencias: frecuencia de positivos del entrenamiento y signo del retorno reciente. Prueba no se usa para elegir época, umbral ni candidato superior.

Cada candidato sella su bloque de prueba. Los bloques previamente reservados se excluyen permanentemente de futuros entrenamientos/validaciones, incluyendo ventanas de variables y etiquetas que los toquen. Los datos nuevos posteriores sí pueden servir para entrenar otro candidato cuando existan suficientes ejemplos. Se reserva entonces otro periodo cronológicamente posterior. Estas reservas pueden reducir mucho el material disponible; se rechaza el trabajo si falta evidencia.

Criterio descriptivo de mejora: Brier de validación al menos 0,01 menor que el modelo activo evaluado en ese mismo periodo (si no fue entrenado allí), o que la referencia constante si no hay modelo activo; mínimo 200 muestras de validación. No es una prueba de significancia ni autoriza promoción automática. Se conservan periodos, timestamps de muestras, hash SHA-256, pesos y datos exactos. La evaluación económica de reglas y red usa el mismo periodo reservado cuando hay especificaciones disponibles.

La red se selecciona por mercado y símbolo. Spot BTC no se puede activar en futuros BTC ni en ETH. Activar una versión previa permite revertir. Los resultados simulados y las evaluaciones no alteran el capital operativo.

## Seguridad y alcance de protección

Clave generada en memoria en cada arranque, intentos de login limitados, sesión de ocho horas, token CSRF, origen exacto, sin CORS y sin registros HTTP que revelen claves. El código y el formulario de login son públicos en loopback; estado, controles y respaldo requieren sesión. La cookie no usa Secure porque el servidor es HTTP de loopback; este diseño no es adecuado para exposición pública. No protege frente a malware con acceso local al equipo o a la base SQLite.
