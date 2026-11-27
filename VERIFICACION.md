> Actualización 25/11/2026: leer AUDITORIA_2026-11-25.txt. Las secciones siguientes conservan verificaciones e incidencias históricas y no describen por sí solas el estado actual. Se comprobaron 79 pruebas Python, las pruebas JS y las etiquetas short en Chrome. No reiniciar ni vaciar la base operativa.

# Resultados reales de verificación

## Automatización

Comando ejecutado sobre el código final:

```text
python -m unittest -v test_lab
Ran 40 tests in 6.559s
OK
```

Salida completa: `verification-tests.txt`. Python 3.14, Windows. `python -m compileall -q .` y `node --check static/app.js` finalizaron con código 0. Node solo se utilizó para verificar sintaxis; no es una dependencia de ejecución.

Cobertura comprobada:

- Presupuesto nominal + comisión ≤ 10 USDT; riesgo reduce tamaño; rechazo por mínimo; redondeo; apalancamiento solo modifica margen.
- Flujo con fixtures identificados: consulta → vela/variables → señal → decisión → orden → ejecución → salida → contabilidad → reinicio sin duplicado.
- Contabilidad spot y futuros, varias posiciones con capital agregado, límite de posiciones/exposición y pérdida diaria.
- Pausa que conserva gestión; detención que conserva posiciones/capital; cierre manual con datos caducados rechazado; salidas por stop/objetivo/tiempo/cambio de señal.
- Duplicados, huecos, cotizaciones/fechas caducadas, desconexión, errores pendientes, contabilidad incoherente y reversión de memoria/disco ante fallo de transacción.
- Persistencia de pausa y precedencia sobre inicio automático.
- Modelo causal reproducible, purga de etiquetas, transformaciones solo de entrenamiento, independencia del conjunto de prueba, exclusión permanente de reservas al entrenar nuevos lotes, rechazo de datos insuficientes.
- Inferencia neuronal con activaciones reales persistidas, compatibilidad por mercado y reversión a reglas.
- Backtest sensible a costes.
- Sesión obligatoria, CSRF, Origin, Host contra DNS rebinding y restauración de un respaldo SQLite real.

Estas pruebas no sustituyen una auditoría de seguridad ni una prueba de carga prolongada. Los fixtures sintéticos se crean en carpetas temporales y nunca se incorporan a los históricos de la aplicación.

## Integración pública real

`python verify_live.py` terminó sin error de integración. Evidencia: `data/verification/live_report.json`, `integration.sqlite`, `dataset.json` y `model.json`.

| Comprobación | Resultado observado |
|---|---|
| BTC spot: especificaciones, bid/ask, velas | Correcto |
| BTC futuros: especificaciones vigentes, bid/ask, velas | Correcto en comprobación final |
| Primer intento de especificaciones futuros | HTTP 403; no se ocultó ni se cambió de ruta para evitarlo |
| Histórico BTC spot | 2.880 velas reales descargadas |
| Entrenamiento y simulación histórica | Completados |
| HTTP local del dashboard | GET `/` respondió 200 |
| ETH real | No probado durante esta entrega |
| Órdenes reales | No implementadas ni enviadas |

La integración de datos, entrenamiento y backtest reales se complementa con la prueba determinista del recorrido operativo. **No se afirma haber realizado una sesión prolongada de trading simulado en vivo**. No se forzaron señales para generar operaciones en la base del usuario.

## Candidato incluido

Versión `eca44370a0b3`, BTC spot, semilla 42, arquitectura 6→8→1. Los trabajos de entrenamiento y backtest terminaron mediante el motor de trabajos que utiliza el dashboard. Datos, pesos y configuración están en `data/models/eca44370a0b3/`.

| Prueba reservada, 571 ejemplos | Red | Referencia constante | Momentum |
|---|---:|---:|---:|
| Acierto | 45,88% | 55,17% | 50,09% |
| Brier, menor es mejor | 0,25331 | 0,24791 | 0,31206 |
| Log-loss, menor es mejor | 0,69982 | 0,68897 | 0,83603 |

El candidato tampoco mejoró el Brier de la referencia en validación. **Evidencia insuficiente de superioridad**. No fue activado.

En el mismo periodo reservado, el backtest con presupuesto de 10 USDT y costes produjo:

- Reglas: 32 operaciones cerradas, resultado del patrimonio **−0,66774 USDT**.
- Red: 4 operaciones cerradas, resultado del patrimonio **−0,08322 USDT**.

La menor pérdida con menos operaciones no prueba superioridad; son muestras cortas, bajo supuestos simplificados. No hay promesa ni evidencia de rentabilidad. Los valores completos, curvas y supuestos están guardados en el modelo; el backtest de reglas sobre todo el histórico es otro trabajo separado, con otro periodo.

## Verificación visual pendiente

Se intentó abrir el dashboard con el navegador integrado, que falló con `unknown or expired node_repl continuation`. El control alternativo de Windows se detuvo porque no pudo determinar la URL del navegador con confianza suficiente para aplicar su política. No se continuaron acciones visuales después de ese bloqueo.

Por lo tanto, **no se verificó visualmente escritorio ni móvil**, ni el recorrido de clics en un navegador. Se implementó CSS adaptable y controles accesibles, y se comprobaron servidor, API, motor y sintaxis; no se confunden esas comprobaciones con revisión visual.

## Condición de entrega

Base operativa: capital virtual inicial 1.000 USDT, reparto 600/400, cero posiciones y cero ejecuciones operativas; datos históricos y candidato disponibles. Recopilación/entradas/gestión e inicio automático desactivados. El servidor de comprobación se detuvo. Abrir con `start.bat` genera una nueva clave de sesión.
