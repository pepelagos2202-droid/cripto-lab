# Cripto Lab / Lagos Quant Lab

**Versión 1.2.0 · Entrega académica · 28 de noviembre de 2026**

Autor: **José Lagos**  
Materia: **Bases de datos**  
Profesor: **Rubén Miguel Rodríguez Rangél**

Sistema local que obtiene datos reales de **MEXC**, guarda su procedencia en SQLite y utiliza reglas o redes neuronales para ejecutar **operaciones simuladas** Spot y Futures. El dashboard presenta decisiones, posiciones, operaciones, comisiones y PnL. No requiere Polymarket porque la consigna permite cualquiera de las dos fuentes.

**Alcance:** precios reales, capital virtual y ejecución local. La conexión privada opcional consulta la cuenta en modo lectura. No coloca órdenes reales ni utiliza un servidor paper oficial de MEXC. La rentabilidad no está demostrada.

## Índice

- [Requisitos de la entrega](#requisitos-de-la-entrega)
- [Abrir](#abrir)
- [Primer uso](#primer-uso)
- [Investigación y modelos](#investigación-y-modelos)
- [Contabilidad y riesgo](#contabilidad-y-riesgo)
- [Datos reales y demostración](#datos-reales-y-demostración)
- [Arquitectura y base de datos](#arquitectura-y-base-de-datos)
- [Versiones y avances](#versiones-y-avances)
- [Git y entrega](#git-y-entrega)
- [Limitaciones y pendientes](#limitaciones-y-pendientes)

## Requisitos de la entrega

| Requisito | Implementación y evidencia | Cómo demostrarlo |
|---|---|---|
| Presentación ejecutiva | Presentación Lagos Quant Lab y guion `PRESENTACION_EJECUTIVA.txt` | Exponer objetivo, arquitectura, resultados y límites |
| Git con el código | Repositorio Git local, etiqueta v1.0.0 y bundle transportable | `git log --oneline`, `git show v1.0.0:README.md` |
| README completo y avances | Este documento y `CHANGELOG.md` | Mostrar instalación, versiones, pruebas y pendientes |
| Datos reales de MEXC | `market.py`, cotizaciones/velas con recepción y origen | Vista general: precio, fecha de recepción, estado de fuente |
| Operaciones y PnL | `engine.py`, `reporting.py`, historial CSV | Operaciones simuladas: long/short, aperturas/cierres y neto |

Repositorio público: https://github.com/pepelagos2202-droid/cripto-lab. La muestra de operaciones puede incluir pérdidas: el requisito exige presentar PnL, no ocultar resultados negativos.

## Abrir

1. Requiere **Python 3.11 o posterior**. Se comprobó con Python 3.14 en Windows. No requiere `pip`, Node ni servicios externos para ejecutar el dashboard.
2. Abre `start.bat` con doble clic. Alternativamente, desde esta carpeta:

   ```powershell
   python app.py --open
   ```

3. Copia la **clave de sesión** que aparece en la consola al formulario del navegador. En una copia limpia se genera al arrancar. El equipo del autor puede conservarla en `.local-password`, archivo local excluido de Git y del paquete. No es una clave de MEXC.
4. Dirección: **http://127.0.0.1:8765**. Mantén la consola abierta. Ctrl+C detiene el servidor.

Si el puerto está ocupado: `python app.py --port 8766 --open`. No ejecutes dos instancias sobre la misma base; el lanzador aplica bloqueo exclusivo.

## Primer uso

- En **Configuración**, elige capital, reparto y límites. Valor inicial: 1.000 USDT virtuales, 60% spot / 40% futuros. La carpeta del autor conserva su experimento: capital inicial 984 USDT y operaciones registradas. El ZIP de entrega conserva una instantánea pero arranca pausado; un clon Git empieza con una base nueva. No reinicies su capital ni asumas que el respaldo está vacío.
- Selecciona mercados y símbolos. Esta versión admite BTC/USDT y ETH/USDT, spot y futuros USDT. No solicita cuenta.
- **Conectar y recopilar** consulta especificaciones, velas cerradas y bid/ask reales. Un error de cualquier fuente seleccionada bloquea globalmente las entradas hasta recuperarse o quitar esa fuente sin posiciones abiertas.
- **Iniciar simulación** habilita entradas y gestión. No garantiza una entrada inmediata: se evalúa una vez por nueva vela cerrada y se registran descartes.
- Observa **Registro y datos** para saber por qué una operación se acepta o rechaza.

| Control | Efecto |
|---|---|
| Conectar y recopilar | Activa consultas públicas; no inicia operaciones salvo autorización de inicio automático previamente guardada |
| Detener datos | Detiene consultas; no modifica capital ni posiciones; las cotizaciones caducadas impiden entradas/cierres |
| Iniciar simulación | Activa entradas y gestión; revoca la pausa manual anterior |
| Pausar entradas | Impide nuevas entradas; sigue gestionando salidas |
| Detener gestión | Impide entradas y salidas automáticas; conserva posiciones |
| Cerrar / Cerrar todas | Salida simulada explícita con cotización reciente; no reinicia capital |

La pausa/detención manual y la autorización de inicio automático se guardan en disco. Una pausa manual prevalece tras reiniciar. Si se dejó una simulación activa, sus controles también se restauran; no se inventan operaciones del periodo con la aplicación cerrada.

## Investigación y modelos

En **Investigación**, selecciona un mercado/par:

1. **Descargar / completar 48 h** incorpora velas públicas de un minuto. Reutiliza bloques completos existentes; los huecos no se rellenan artificialmente. Se acumulan los periodos descargados/observados, no se borran históricos anteriores.
2. **Entrenar candidato** requiere al menos 600 ejemplos etiquetados válidos, aproximadamente 625 velas continuas. Guarda pesos, datos exactos, hash, semilla, configuración, periodos, métricas y activaciones cuando después se use el modelo.
3. Consulta métricas de entrenamiento/validación/prueba y referencias. El candidato **no se activa automáticamente**.
4. **Activar esta versión** selecciona la política neuronal compatible. **Usar reglas** vuelve a la referencia. Puedes activar otra versión anterior del mismo mercado/par.
5. **Simular histórico** usa la política seleccionada; si es neuronal, comienza en su reserva de prueba. Es investigación retrospectiva. No modifica posiciones, capital ni eventos de la sesión simulada.

La descarga/entrenamiento se ejecuta en un hilo separado; la recopilación puede continuar. Se permite un trabajo de investigación a la vez. Los trabajos interrumpidos se identifican al reiniciar. No se repite entrenamiento sobre el mismo hash de datos.

La entrega conserva modelos clásicos 6→8→1 y multicapa 6→16→8→1. Las cuatro políticas activas de la instantánea del 26/11/2026 son neuronales multicapa. Cada versión tiene un identificador distinto del número de versión de la aplicación. Consulta `evidence/entrega-resultados.json` para los identificadores de la instantánea. La evaluación no demuestra superioridad sobre las referencias. Un modelo activo puede producir ESPERAR y no abrir posiciones.

## Contabilidad y riesgo

- Un único capital; se reparte explícitamente entre dos saldos. No se duplica.
- Presupuesto de entrada predeterminado: **10 USDT = nominal + comisión de entrada**. El tamaño se redondea hacia abajo al incremento admitido, nunca hacia arriba para forzar un mínimo.
- En futuros, `margen = nominal / apalancamiento`. El apalancamiento **no multiplica** el nominal presupuestado.
- La comisión usada es el máximo entre la tarifa pública consultada y 0,05% por lado; es un supuesto conservador, no la tarifa personalizada del usuario. Se conserva por posición.
- Cantidades spot, contratos, tamaño de contrato, mínimos, máximos y ticks provienen de MEXC. Especificaciones ausentes/caducadas bloquean entradas.
- Riesgo estimado: stop + comisiones de ambos lados + deslizamiento. Reduce el presupuesto si hace falta. No garantiza pérdida máxima ante huecos.
- Máximo global de posiciones y exposición nominal de entrada. Una posición por mercado/par (long en Spot; long o short neuronal en Futures): hasta cuatro posiciones con el universo actual. El límite configurable puede ser menor.
- Pérdida diaria opcional en USDT (0 desactivada), sobre patrimonio valorado, con cambio de día UTC. No cierra posiciones automáticamente.
- Spot reserva el nominal; futuros reserva margen. El saldo libre agregado, patrimonio, nominal, margen, PnL monetario, variación de precio y rendimiento sobre margen son magnitudes distintas.
- Los parámetros de salida quedan congelados al abrir una posición; cambiar configuración afecta entradas futuras. Capital y reparto quedan bloqueados después de la primera operación. Para otro capital, usa una base nueva: `python app.py --data data/otro-experimento.sqlite --port 8766 --open`.

## Límites importantes

Esto es un simulador pequeño, no una réplica del motor de MEXC:

- Posiciones long en Spot y long/short neuronales en Futures, con órdenes market simuladas; no órdenes limit, ejecuciones parciales, profundidad/colas, latencia de exchange ni impacto real.
- Datos REST cada 15 segundos por defecto, no WebSocket. La gestión puede omitir movimientos entre consultas. Un stop se ejecuta al precio observado con deslizamiento, no a un precio garantizado.
- Futuros usa margen aislado simplificado. **No implementa funding, liquidación exacta, niveles de mantenimiento ni mecanismo de seguros**. El apalancamiento se limita a 5× y la duración a cuatro horas; esto no elimina esa limitación. Un hueco grande puede generar saldo negativo: se conserva la pérdida y se bloquean nuevas entradas.
- No reconstruye ejecuciones durante desconexiones. Registra el hueco y gestiona al primer precio nuevo observado. Las velas recuperadas se marcan como histórico/catchup.
- Backtest individual por mercado/par, una posición a la vez; no es un backtest conjunto de cartera. Usa el reparto asignado, comisión, spread fijo y deslizamiento configurados. Entrada en apertura siguiente a la señal; si stop y objetivo se tocan en una vela, se aplica primero el stop. Especificaciones y tarifas consultadas son actuales, no un archivo histórico de cambios del exchange.
- Las salidas sigmoidales de la red son experimentales y **no están calibradas**. Existe calibración opcional por versión con datos separados; no se aplica automáticamente. Ver CALIBRACION.md. No hay búsqueda extensa de hiperparámetros. Se muestran métricas, no afirmaciones de capacidad predictiva.
- Históricos de dos días son insuficientes para validar estabilidad entre regímenes. No se calculan intervalos de confianza ni validación walk-forward extensa. Los ejemplos de cinco minutos se solapan; las métricas no representan observaciones estadísticamente independientes.
- La lectura de históricos crece con la base; no hay política automática de retención/archivado. Para sesiones muy prolongadas puede requerirse optimización.
- Se verificaron controles y filtros en Chrome y anchos móviles antes del último rediseño. La revisión visual final de la nueva identidad sigue pendiente por bloqueo de la herramienta de navegador; las pruebas JavaScript pasan.

## Respaldo y recuperación

Desde el dashboard, **Descargar respaldo** produce un ZIP con código, instantánea SQLite consistente y archivos de modelos/investigaciones. No incluye las claves privadas de MEXC guardadas en memoria. El secreto local `.local-password` no forma parte del código compartido. Para entrega utiliza `package_delivery.py`, que crea una copia pausada. Con el servidor apagado también puedes copiar toda esta carpeta; no copies únicamente `lab.sqlite` mientras está activo porque puede haber cambios en el WAL.

Para restaurar: extrae el ZIP en una carpeta nueva, conserva `data/lab.sqlite`, `data/models` y `data/research`, y ejecuta `start.bat`. Las claves únicas de velas y decisiones persistidas evitan duplicar entradas después de reiniciar. El ZIP de entrega adjunto contiene además los datos e informes de verificación.

## Acceso privado desde celular

La aplicación escucha exclusivamente en `127.0.0.1`. No hay publicación, apertura de puertos, túnel público ni configuración de red automática.

Para acceder desde un celular, una opción es un **túnel SSH privado ya configurado** hacia esta computadora: puerto local del celular 8765 → `127.0.0.1:8765` de la computadora; abre `http://127.0.0.1:8765` en el celular. Necesita un cliente SSH con redirección local y un servidor SSH de confianza accesible por red privada/VPN. No se instalaron ni configuraron esos componentes. La sesión del dashboard sigue requiriendo su clave. No cambies el servidor a `0.0.0.0` ni desactives las validaciones de Host/Origin para hacerlo accesible. Una publicación HTTPS mediante proxy necesitaría una implementación y revisión separadas.

## Pruebas y archivos

```powershell
python -m unittest discover -q
python verify_live.py
```

La segunda orden necesita Internet, descarga datos públicos y usa `data/verification/`, separada de la sesión operativa. Sus pruebas no envían órdenes reales. Consulta `VERIFICACION_ENTREGA.txt`, `ARQUITECTURA.md` y `FUENTES_MEXC.md`. Los documentos de auditorías anteriores describen estados históricos.

## Datos reales y demostración

Los endpoints públicos de MEXC proporcionan especificaciones, velas cerradas y bid/ask. Los datos se consultan mediante REST, no mediante streaming WebSocket. La interfaz presenta la hora de recepción y los estados de error/espera. No genera velas artificiales para rellenar huecos. Los datos sintéticos se usan únicamente en pruebas aisladas.

1. Abrir **Vista general**, conectar recopilación y comprobar recepción reciente en Spot/Futures BTC/ETH.
2. Mostrar el gráfico y los marcadores de ejecuciones virtuales. El precio de ejecución incorpora supuestos de spread/deslizamiento.
3. En **Operaciones simuladas**, filtrar dirección `short` o `long` y mostrar apertura y cierre. Una compra también puede cerrar un short: dirección y efecto están separados.
4. Mostrar el **PnL realizado neto**, las comisiones y, cuando existan posiciones abiertas, el PnL flotante.
5. Exportar CSV y mostrar el registro del modelo/motivo. Los resúmenes cubren todas las coincidencias; la tabla limita la visualización a las últimas 500 ejecuciones.
6. Explicar que `ESPERAR` es una decisión válida. No hay que reducir el umbral ni forzar operaciones para una exposición.

La muestra estática reproducible está en `evidence/entrega-resultados.json` y `evidence/operaciones.csv`. No representa una cotización en vivo. Cada regeneración puede incorporar operaciones posteriores. La instantánea de entrega contiene 402 ejecuciones, 201 cierres y PnL neto realizado de −17.671571 USDT. Son resultados simulados del historial completo, no una prueba fuera de muestra de una única estrategia.

### Interpretación del PnL

- Spot/long: bruto = (precio de salida − precio de entrada) × cantidad.
- Futures: bruto = dirección × (salida − entrada) × contratos × tamaño del contrato; dirección +1 long, −1 short.
- Neto de un cierre = bruto − comisión de entrada − comisión de salida.
- PnL flotante valora las posiciones abiertas al precio observado. No es un beneficio realizado.
- El patrimonio incorpora saldos, fondos reservados y flotante. El nominal y el margen son métricas distintas.
- No restar de nuevo las comisiones al neto. La suma de comisiones de un filtro puede incluir aperturas cuyo cierre queda fuera del periodo.

El diagnóstico compara bruto y neto sobre cierres con ambos datos, separa grupos por mercado/dirección, calcula factor de beneficio y media por cierre y cuenta cierres de hasta dos minutos. Indica muestras incompletas. No atribuye causalidad ni predice beneficios.

## Arquitectura y base de datos

| Archivo | Responsabilidad |
|---|---|
| `app.py` | HTTP local autenticado, API, sesiones y respaldo |
| `market.py` | Datos públicos MEXC, caché y espera ante rate limit |
| `engine.py` | Estado, simulación, límites, contabilidad y persistencia |
| `research.py` | Variables causales, redes, calibración y backtest |
| `private_readonly.py` | Consulta privada opcional, credenciales en memoria |
| `reporting.py` | Historial completo, filtros, diagnóstico y CSV |
| `static/` | Dashboard HTML/CSS/JS sin CDN |
| `test_*.py`, `test_*.js` | Verificación automática |
| `package_delivery.py` | Copia de entrega pausada y SQLite consistente |

SQLite usa WAL y transacciones. `kv` almacena estado/configuración, `candles` velas con clave única mercado/base/tiempo, `quotes` cotizaciones, `events` decisiones y ejecuciones, `models` versiones y `jobs` investigaciones. Los identificadores dentro del JSON de eventos forman relaciones lógicas, no claves foráneas declaradas. Véase `BASE_DATOS_RESUMEN.txt`.

Flujo: proveedor MEXC → validación/almacenamiento → variables de velas cerradas → modelo → controles y riesgo → ejecución virtual → contabilidad y eventos → dashboard/CSV.

### Seguridad

Servidor limitado a loopback; cookie HttpOnly/SameSite=Strict, token CSRF y validación Host/Origin. Las claves MEXC permanecen en memoria durante la sesión. No se necesitan para consultar datos públicos ni operar virtualmente. El repositorio excluye secretos, bases del usuario y archivos temporales. Nunca pegar claves en issues o commits. No habilitar permisos de trading/retiro para este proyecto.

## Versiones y avances

El versionado Git comienza con **v1.0.0**. Los hitos anteriores son una reconstrucción documental del trabajo, no etiquetas ni commits históricos inventados.

| Etapa documentada | Avance |
|---|---|
| 19–20/11/2026 | Simulación local, datos públicos, almacenamiento, interfaz e investigación con red clásica |
| 21–24/11/2026 | Lectura privada opcional, historial y diagnóstico de conexión; controles para evitar acciones duplicadas |
| 24–25/11/2026 | Etiquetas long/short explícitas, shorts neuronales en Futures, calibración por versión y arquitectura multicapa |
| 26/11/2026 · v1.0.0 | Informe completo y CSV, evaluación de modelos, diagnóstico de costes, identidad Lagos Quant Lab, control de consultas y paquete de entrega |

Detalles y pendientes en `CHANGELOG.md`. Los identificadores de modelo reflejan versiones de pesos/datos y no sustituyen la versión del software.

## Git y entrega

Desde esta carpeta:

```powershell
git status
git log --oneline --decorate
git show v1.0.0:README.md
python -m unittest discover -q
node test_charts.js
node test_session_controls.js
node test_signal_view.js
node test_network.js
python package_delivery.py
```

Python 3.14 se utilizó en la verificación. Node es opcional y solo necesario para las pruebas JavaScript. La aplicación no tiene dependencias pip externas. Las 84 pruebas Python y las cuatro suites JavaScript pasaron el 26/11/2026; consulta `VERIFICACION_ENTREGA.txt` para alcance y límites.

Para recibir el código desde el bundle adjunto:

```powershell
git clone Cripto-Lab-v1.0.0.bundle cripto-lab
cd cripto-lab
python app.py --open
```

Un clon de código arranca sin historial del autor. Para mostrar operaciones guardadas usa el ZIP de entrega, que contiene una instantánea consistente de datos y modelos y arranca pausado. El CSV de evidencia permite revisar las operaciones sin ejecutar el sistema.

Código publicado en https://github.com/pepelagos2202-droid/cripto-lab, rama `main`, con los cambios de la versión 1.2.0. No incluir `.local-password`, `.env`, claves API ni la carpeta `data`.

## Limitaciones y pendientes

La aplicación funcional no implica estrategia rentable. Los modelos activos no demuestran ventaja frente a referencias. La muestra mezcla versiones y regímenes. Falta validación temporal extensa, intervalos de incertidumbre y modelado completo de funding/liquidación/ejecución. La red no aprende de forma continua: entrenar crea una versión y activar es un paso independiente.

Siguientes experimentos: medir la sensibilidad de salidas a cambios de señal y evaluar umbrales separados en validación. Cualquier selección debe comprobarse después en datos nuevos, con costes y sin reutilizar la prueba para ajustar parámetros. No se ha activado ese cambio de estrategia.

Antes de exponer: comprobar Internet, recepción reciente de MEXC, estado de controles, acceso al ZIP y apertura de la presentación. Si MEXC limita consultas, mostrar el estado y la evidencia histórica, identificándola como tal. La revisión visual final de la última identidad permanece pendiente. El código está disponible en el repositorio público.

## Asistente del proyecto — 1.1.0 (27/11/2026)

Abre **Asistente del proyecto** en el menú lateral, selecciona mercado y escribe una pregunta o pulsa un ejemplo. Explica las seis entradas, arquitecturas, calibración, long/short, datos MEXC y SQLite. Consulta el estado y modelo seleccionados, motivos registrados y PnL del historial completo para ese mercado. Cada respuesta incluye fuente y hora; no se actualiza automáticamente después de contestar.

Es un asistente educativo local basado en temas y respuestas verificadas, **no un LLM ni un chat de propósito general**. No necesita otra API, no transmite las preguntas a terceros, no ejecuta operaciones y no modifica modelos ni umbrales. Rechaza preguntas vacías o de más de 1000 caracteres, y declara cuándo no puede responder. No mantiene memoria semántica entre preguntas: incluye el tema en cada consulta. La conversación se conserva solo en memoria de la pestaña, con hasta 40 mensajes visibles; se borra al limpiar o recargar. No introducir secretos.

Endpoint `POST /api/chat`, protegido por sesión y CSRF. Implementación: `assistant_local.py`, `static/chat.js`. Pruebas: `python -m unittest test_assistant_local -q`.

## Ayuda contextual (1.2.0)

Clic derecho sobre un componente o el botón **?** abre su explicación: qué es, cómo funciona y cómo interpretarlo. **Modo explicación**, en la cabecera, convierte los clics en consultas de ayuda y bloquea acciones y formularios mientras está activo. Cerrar cierra la explicación; Escape cierra el diálogo y, fuera de él, desactiva el modo. Los campos conservan su menú nativo de edición al hacer clic derecho.

Verificación: 88 pruebas Python y suites JavaScript de ayuda, asistente, gráficos, controles, señales y red aprobadas. La ayuda no realiza peticiones ni modifica el motor de simulación.
