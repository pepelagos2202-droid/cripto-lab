> Actualización 25/11/2026: leer AUDITORIA_2026-11-25.txt. Las secciones siguientes conservan verificaciones e incidencias históricas y no describen por sí solas el estado actual. Se comprobaron 79 pruebas Python, las pruebas JS y las etiquetas short en Chrome. No reiniciar ni vaciar la base operativa.

# Continuar Cripto Lab

## Diagnóstico 401 de futuros (21/11/2026)

Usuario confirmó los permisos correctos y que Spot conecta; futuros devuelve HTTP 401. Se actualizó `private_readonly.py`: errores conservan únicamente el código numérico del proveedor y una descripción local segura, cabecera Content-Type JSON en futuros, firma usando hora pública de MEXC. Hora pública probada: diferencia local aproximada −0,2 s; no demuestra que el reloj fuera la causa. No se afirma haber resuelto la autenticación: falta que el usuario reintroduzca las claves en la sesión reiniciada y pruebe de nuevo. Nunca solicitar secretos por chat ni extraer memoria del proceso. No cambiar hosts ni aumentar permisos para eludir el rechazo. Pruebas adicionales de error HTTP sin filtración y timestamp firmado en `test_private_readonly.py`.

## Cuenta real de solo lectura

El usuario aclaró que quiere consultar sus órdenes REALES de spot y futuros. Se añadió `private_readonly.py`, formulario local y pestaña separada «Cuenta real · lectura». Leer `CUENTA_REAL.md`. No conectar el simulador a ejecución real. Nunca guardar claves de usuario en archivos/chat. Faltan prueba autenticada con claves introducidas por el usuario, órdenes especiales, saldos/historial y réplica visual de terminal. Pasaron 52 pruebas; no declarar esos pendientes terminados.

## Actualización posterior: señales explícitas

Leer primero `REVISION_SENALES.md`. Se corrigieron explicación de señales, decisiones SELL, selección de inferencia por modelo activo y datos caducados. Se añadieron `demo_signals.py`, `test_signals.py`, `test_signal_view.js` y `static/signal-view.js`. Pasaron 46 pruebas Python, pruebas JS y nueve casos offline reproducibles. Evidencia en `evidence/`.

El usuario cambió el capital a 984 USDT y habilitó recopilación, entradas, gestión e inicio automático. Se conservaron sus opciones. El proceso actualizado sigue usando su base, que ahora puede contener posiciones y ejecuciones reales del **simulador**. No asumir el estado vacío de la entrega original descrita más abajo; no ejecutar `work/prepare_delivery.py` ni reiniciar capital. El nuevo respaldo actualizado conserva una instantánea del estado operativo, incluidos controles activos. Revisar esos controles antes de restaurar/iniciar un experimento desde el respaldo.

## Estado de entrega

Proyecto independiente en esta carpeta, Python estándar y frontend HTML/CSS/JS. No se modificaron proyectos anteriores ni se copió código de otro proyecto. Arranque: `python app.py --open` o `start.bat`. No hay claves de exchange. Escucha solo en loopback.

Implementado: datos públicos MEXC spot/futuros; recopilación persistente; controles independientes; capital repartido; presupuesto nominal con comisión; tamaños/contratos; posiciones largas; salidas por precio/tiempo/señal; límites y bloqueo de errores; SQLite y recuperación; red entrenable/versionada; políticas por mercado; investigación en segundo plano; reservas de evaluación; backtest con costes; sesión/CSRF/Origin; exportación recuperable.

La entrega trae históricos reales BTC, candidato spot `eca44370a0b3`, evaluaciones y base operativa sin posiciones. **No activar automáticamente**: el modelo no superó la referencia. Recopilación, entradas e inicio automático se entregan desactivados.

## Verificaciones y pendientes

Consultar `VERIFICACION.md` y `verification-tests.txt` para el resultado final real. Integración pública de BTC spot y futuros respondió; primer intento de futuros fue 403. No ocultar fallos intermitentes.

Pendiente: revisión visual desktop/móvil y prueba manual de todos los controles en navegador. El intento con CUA falló con `unknown or expired node_repl continuation`; el intento alternativo se detuvo porque no pudo verificar la URL del navegador con suficiente confianza. No se debe presentar como una revisión visual exitosa.

Limitaciones funcionales deliberadas, no implementadas: shorts, limit/partial fills, funding/liquidación exacta de perpetuos, tiers de margen, profundidad/impacto, replay de desconexiones, backtest conjunto de cartera, WebSocket, universos distintos de BTC/ETH, instalación de acceso móvil privado. Ver README para su efecto.

Investigación pendiente para cualquier uso serio: datos de más regímenes y periodos, incertidumbre estadística, evaluación walk-forward extensa, calibración y reproducción de costes históricos. Nunca interpretar la animación de nodos ni accuracy como demostración de rentabilidad.

## Próxima sesión

1. Leer README, ARQUITECTURA y FUENTES_MEXC.
2. Respetar la base y los cambios del usuario. No resetear capital ni borrar posiciones para facilitar pruebas.
3. Ejecutar `python -m unittest -v test_lab`. Las pruebas usan bases temporales.
4. Ejecutar `python verify_live.py` solo para comprobación de datos públicos; mantiene base separada.
5. Si se dispone de navegador verificable, abrir el servidor local y revisar 1440px/390px, login, configuración, controles, tablas, modelos y activaciones. No exponer públicamente.
6. Antes de cambios en persistencia, descargar respaldo o cerrar servidor y copiar carpeta completa.

## Archivos relevantes

`engine.py`: estado y transacciones. `market.py`: lista blanca GET y tamaños. `research.py`: red y backtest. `app.py`: servidor/seguridad/backup. `static/`: dashboard. `test_lab.py`: regresiones. `data/lab.sqlite`: estado operativo. `data/models/`: versiones + datasets exactos. `data/research/`: experimentos reproducibles. `data/verification/`: integración real separada. Las pruebas sintéticas no deben mezclarse con estos datos.
