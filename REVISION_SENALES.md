# Diagnóstico y corrección de señales

## Resultado

El motor sí recibía datos y calculaba señales. El problema principal era de trazabilidad: la pantalla mostraba «Señal sin entrada» sin exponer la comparación que produjo ese resultado. Además, las ventas por cierre no aparecían en la tabla de decisiones y la red podía mostrar la última inferencia de una versión anterior.

La actualización está cargada en el servidor local. Recarga el navegador con Ctrl+F5 y entra con la clave del proceso actual. En **Vista general → Señales y ejecución · SIMULACIÓN** se muestran por mercado:

- COMPRAR, ESPERAR, MANTENER, CERRAR/VENDER o SIN SEÑAL VIGENTE.
- Política, modelo, fecha de cierre de vela y fecha de evaluación.
- Valor neuronal y umbral, o retornos y condiciones de la estrategia de reglas.
- Bloqueos y controles; última decisión efectiva y su motivo.

Una señal de compra no significa que se ejecutó una compra. Vender significa cerrar una posición larga; no hay posiciones cortas.

## Diagnóstico mientras corría

En la lectura inicial había cuatro fuentes recibiendo datos con edades aproximadas de 11–14 segundos, ninguna fuente en error y ninguna posición abierta. El modelo activo de BTC spot era `9b06b68b553e`.

La predicción revisada de BTC spot fue **0,586426**, menor que **0,60**. Las reglas de los otros mercados no cumplían todas sus condiciones; por ejemplo, futuros ETH tenía retorno logarítmico de cinco minutos positivo (0,000873), pero de veinte minutos negativo (−0,009161). Esperar era el resultado correcto.

Durante la investigación, el motor original registró compras simuladas en ETH spot y BTC futuros cuando cambiaron las condiciones del mercado; no se forzaron señales. Después de cargar la actualización, la API autenticada respondió HTTP 200, la contabilidad fue coherente y el modelo de la inferencia coincidió con el activo. Se observaron estados WAIT, HOLD y BUY con sus motivos.

Futuros ETH tenía señal BUY pero fue descartado por el mínimo del mercado: en otra observación, su nominal mínimo era aproximadamente **17,3394 USDT**, por encima del presupuesto **10 USDT**. El apalancamiento no multiplica ese presupuesto. No se cambió el presupuesto ni se eliminó esta protección.

Son observaciones fechadas, no estados permanentes. Los datos y las posiciones continúan cambiando porque el usuario había dejado recopilación, entradas y gestión activas. Se conservaron esas opciones, la configuración completa, el capital inicial de 984 USDT y el modelo seleccionado. No se cerraron posiciones manualmente ni se reinició el capital para hacer las pruebas.

Evidencia: `evidence/diagnosis-before.json`, `evidence/diagnosis-after.json` (respuesta autenticada) y `evidence/live-followup.json` (lectura posterior de la base en ejecución). No contienen claves de sesión.

## Correcciones

1. Estado de señal por mercado, separado de la decisión de ejecución. Se explican umbrales y bloqueos sin reducirlos a un mensaje genérico.
2. Los cierres generan también una decisión SELL visible; las órdenes y ejecuciones originales siguen conservándose.
3. Las inferencias se buscan por mercado y modelo activo en el registro completo, no solo en los últimos 200 eventos globales. Una versión anterior no ocupa el lugar de la seleccionada.
4. Cambiar de modelo permite registrar su inferencia sobre la vela disponible sin reiniciar el bloqueo de una operación por vela. Prueba específica de que no duplica órdenes.
5. Datos incompletos, con huecos, caducados o futuros no generan una predicción presentada como vigente. La vista diferencia inferencia histórica y vigente.
6. Los estados y resultados se conservan en SQLite y se exponen mediante la API del dashboard. No se cambiaron reglas, umbral 0,60, pesos de modelos ni límites de riesgo para provocar compras.

## Demostración reproducible ejecutada

Desde la carpeta del proyecto:

```powershell
python demo_signals.py
```

Usa proveedores sustitutos con **datos sintéticos**, bases temporales y ningún acceso de red. Ejecuta la misma recopilación/motor/contabilidad que el dashboard. No toca `data/lab.sqlite`. Las redes constantes de prueba son fixtures **no entrenados** para comprobar la conexión entre inferencia, umbral y ejecución; no son modelos ofrecidos como rentables.

| Entrada/condición | Resultado esperado | Resultado real |
|---|---|---|
| 30 cierres planos a 100 | Esperar | WAIT; 0 ejecuciones |
| Cierres crecientes 100 → 102,9; últimos seis 102,4…102,9 | Comprar | BUY; 1 ejecución local |
| Reinicio, misma vela de la compra anterior | No duplicar | Una sola posición y ejecución de entrada |
| Tras la compra, bid baja a 95 | Cerrar por stop | SELL; posición cerrada, PnL neto −0,788026 USDT |
| Misma subida, entradas pausadas | Señal positiva sin operar | Señal BUY, decisión WAIT; 0 ejecuciones |
| Fixture neuronal con salida 0,55 | Esperar | WAIT; 0 ejecuciones |
| Fixture neuronal con salida 0,75 | Comprar | BUY; 1 ejecución local |
| Ventana con diez minutos de retraso | Bloquear | Sin señal vigente; 0 ejecuciones |
| Falta una vela en la ventana | Bloquear | Sin variables completas; 0 ejecuciones |

En el caso creciente, los retornos logarítmicos son 0,00487093 (5m) y 0,01962772 (20m): superan 0,0005 y 0 respectivamente. En todos los casos la contabilidad comprobada fue coherente. El hueco de precio de la prueba de stop demuestra que la pérdida no se limita al porcentaje nominal del stop.

Salida exacta, variables y comparaciones: `evidence/demo-signals.json`. Las aserciones hacen fallar el comando si el resultado real no coincide.

## Pruebas

```text
python -m unittest -v test_lab test_signals
Ran 46 tests in 6.822s
OK

node test_signal_view.js
PASS: active-model selection, stale suppression, BUY/SELL/WAIT/HOLD rendering,
HTML escaping, actual fill distinction
```

Registro Python: `evidence/signal-tests.txt`. También pasaron compilación Python y comprobación de sintaxis de `static/app.js`. Las pruebas HTTP comprueban sesión, respuesta de estado y publicación del nuevo recurso JavaScript. Las pruebas JavaScript ejecutan las funciones reales de presentación, no una copia de ellas.

La primera ejecución de pruebas HTTP estuvo bloqueada por los permisos de sockets de la sesión (WinError 10013); tras conceder acceso de red, la ejecución final completa pasó. Una comprobación HTTP adicional después del nuevo mensaje del usuario volvió a quedar bloqueada por ese permiso de sesión; no invalida el HTTP 200 previamente comprobado. La lectura posterior de SQLite confirmó que el proceso seguía recopilando datos.

**No se realizó una nueva comprobación visual automatizada en navegador.** Los resultados anteriores verifican motor/API y funciones de presentación, no equivalen a una prueba visual de escritorio o móvil. Se mantienen las limitaciones del README: muestreo REST, solo largos, futuros simplificados sin funding/liquidación exacta y modelo experimental sin evidencia de superioridad.
