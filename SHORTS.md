# Long y short en simulación

La política neuronal usa dos umbrales globales configurables en Configuración:
long >= 0.60 y short <= 0.40 por defecto. El umbral short debe ser menor que
el long. Spot nunca abre shorts. La estrategia de reglas conserva su lógica
long original. Una puntuación baja no es una probabilidad validada de caída:
la etiqueta original incluye tanto precios planos como bajadas.

Futures abre short vendiendo al bid, con deslizamiento adverso y redondeo hacia
abajo. Cierra comprando al ask, con deslizamiento y redondeo hacia arriba.
El resultado bruto es (entrada - salida) × unidades. Se descuentan ambas
comisiones; el efectivo recibe el margen reservado más el resultado bruto
menos la comisión de cierre. Las cantidades de Futures son contratos; las
unidades usan el tamaño del contrato de MEXC.

El short gana cuando el precio baja; stop cuando sube, objetivo cuando baja.
Se cierra también por duración máxima o cuando la señal deja de ser short.
En la zona neutral se cierran posiciones existentes y no se abren otras.
No se reabre en el mismo ciclo en que se cierra. Se conserva el control
persistente de una decisión por vela y una posición por mercado/par.
Pausar entradas conserva la gestión; detener gestión no cierra posiciones.

Las posiciones antiguas sin dirección se interpretan como long. El historial
no se reescribe. Las nuevas ejecuciones guardan dirección, efecto abrir/cerrar
y lado comprar/vender; los gráficos y resultados incluyen cierres short.

El backtest usa la misma dirección y umbrales, entrada en la apertura siguiente,
costes adversos y prioridad del stop cuando la vela toca ambos límites.
Es retrospectivo y simplificado: no hay funding, liquidación exacta ni cola
del libro. Un hueco puede exceder el margen o riesgo estimado. Los resultados
no prueban rentabilidad. Ninguna orden se envía a MEXC.
