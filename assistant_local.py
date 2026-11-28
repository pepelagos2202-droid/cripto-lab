"""Bounded educational Q&A. No external model, secrets, network or mutations."""
import re
import time
import unicodedata
import reporting

SUGGESTIONS = ['¿Cuáles son las 6 entradas?', '¿Qué modelo está activo?', '¿Por qué no opera?', '¿Cuál es mi PnL?', '¿Cómo funciona un short?', '¿Cómo calibro la red?']

def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c) != 'Mn')

def answer(question, engine, market='spot:BTC'):
    if not isinstance(question, str) or not question.strip() or len(question) > 1000:
        raise ValueError('Escribe una pregunta de entre 1 y 1000 caracteres.')
    if market not in ('spot:BTC', 'spot:ETH', 'futures:BTC', 'futures:ETH'):
        raise ValueError('Mercado inválido')
    q = normalize(question)
    words = set(re.findall(r'[a-z0-9]+', q))
    def has(*terms): return any(t in words for t in terms)
    source = 'Guía del proyecto'
    supported = True
    if has('clave', 'contrasena', 'secret', 'password', 'token'):
        text = 'No consulto ni muestro contraseñas o claves API. Los precios públicos y la simulación no necesitan una clave MEXC. Para consultar tu cuenta usa exclusivamente el formulario Cuenta real · lectura. No escribas secretos en el chat.'
        source = 'private_readonly.py · separación de credenciales'
    elif has('entradas', 'variables', 'indicadores', 'inputs', 'volatilidad', 'volumen', 'retorno', 'retornos', 'rango') and not has('bloqueadas', 'pausadas') or '6 entradas' in q:
        text = ('La red recibe seis indicadores calculados con 21 velas cerradas consecutivas de un minuto:\n'
                '1. Retorno logarítmico de 1 minuto: ln(cierre actual / cierre anterior).\n'
                '2. Retorno logarítmico de 5 minutos.\n'
                '3. Retorno logarítmico de 20 minutos.\n'
                '4. Volatilidad: desviación estándar poblacional de los 20 retornos de un minuto.\n'
                '5. Rango: (máximo − mínimo de la última vela) / cierre.\n'
                '6. Volumen relativo: volumen de la última vela / promedio de las 20 anteriores − 1. Si ese promedio es cero, usa 0.\n'
                'Antes de entrar a la red se estandarizan con medias y desviaciones del entrenamiento y se acotan a ±8. La etiqueta indica si el cierre subirá dentro de cinco minutos.')
        source = 'research.py · features, forward y HORIZON'
    elif has('pnl', 'ganancia', 'ganancias', 'perdida', 'perdidas', 'resultado', 'resultados', 'comisiones', 'rentable', 'rentabilidad'):
        with engine.lock:
            r = reporting.report(engine.db, {'market': market})
        s = r['summary']; d = r['diagnostics']['total']
        text = f"Historial completo de {market}: {s['executions']} ejecuciones y {s['closes']} cierres. PnL realizado neto: {s['net']:.4f} USDT simulados. {s['wins']} cierres positivos y {s['losses']} negativos."
        if d['gross'] is not None:
            text += f"\nEn {d['cost_sample']} cierres con bruto registrado: bruto {d['gross']:.4f} USDT y comisiones de ida y vuelta {d['roundtrip_fees']:.4f} USDT."
        text += '\nEl neto ya descuenta las comisiones: no las restes otra vez. Esto excluye PnL flotante de posiciones abiertas y puede mezclar modelos. Es un resultado histórico, no una predicción de rentabilidad.'
        source = 'reporting.py · eventos fill de SQLite, mercado seleccionado'
    elif has('calibrar', 'calibro', 'calibracion', 'calibrado'):
        text = 'Calibrar ajusta la interpretación de la salida de la red usando datos separados; no garantiza ganancias ni obliga a operar más. En Investigación elige el mercado y pulsa Calibrar modelo activo. Necesita datos nuevos posteriores a su evaluación. El trabajo crea otra versión para revisar y activar explícitamente. Si faltan datos, revisa Trabajos y evaluaciones. Tener un modelo activo no significa que esté calibrado.'
        source = 'CALIBRACION.md · flujo de calibración'
    elif has('capa', 'capas', 'arquitectura', 'multicapa', 'modelo', 'modelos', 'activa', 'activo', 'neuronal', 'neurona', 'neuronas'):
        s = engine.snapshot()
        mid = s['active'].get(market)
        model = next((m for m in s['models'] if m['id'] == mid), None)
        policy = s['policy'].get(market, 'rules')
        text = f"{market}: política seleccionada {policy}; modelo guardado {mid or 'ninguno'}."
        if model:
            layers = model['data'].get('layers')
            architecture = [6] + [len(layer['biases']) for layer in layers] if layers else [6, 8, 1]
            text += '\nArquitectura de esa versión: ' + ' → '.join(map(str, architecture)) + '.'
        text += '\nLa arquitectura clásica tiene una capa oculta (6 → 8 → 1); la multicapa tiene dos (6 → 16 → 8 → 1). Las seis entradas describen precio y volumen; la salida estima una subida a cinco minutos. Entrenar crea un candidato, no lo activa automáticamente. Más capas no garantizan una mejora. Si la política es rules, el modelo guardado no dirige las entradas.'
        source = 'Estado actual, modelos guardados y MULTICAPA.md'
    elif has('opera', 'operando', 'abre', 'abriendo', 'operaciones', 'esperar', 'detuvo', 'paro', 'estado', 'bloqueadas', 'pausadas', 'umbrales', 'umbral', 'iniciar'):
        s = engine.snapshot(); a = s['signal_summary'].get(market, {})
        text = f"{market}: recopilación {'activa' if s['collecting'] else 'detenida'}, entradas {'habilitadas' if s['entries'] else 'pausadas'} y gestión {'activa' if s['managing'] else 'detenida'}."
        text += '\nSeñal: ' + str(a.get('signal_action', 'sin evaluación')) + '. ' + str(a.get('explanation', 'No hay una evaluación registrada para este mercado.'))
        if a.get('block'): text += '\nBloqueo de datos: ' + str(a['block'])
        if s.get('errors'): text += '\nHay errores de fuentes que pueden bloquear nuevas entradas. Consulta Vista general.'
        if not s.get('accounting_ok'): text += '\nLa contabilidad no supera la verificación; nuevas entradas bloqueadas.'
        text += f"\nUmbrales configurados: long ≥ {s['config'].get('long_threshold', .6):.4f}; short Futures ≤ {s['config'].get('short_threshold', .4):.4f}."
        last = a.get('last_decision')
        if last: text += '\nÚltima decisión guardada (puede ser histórica): ' + str(last.get('reason', 'Sin motivo registrado'))
        text += '\nIniciar simulación habilita la evaluación, no garantiza una entrada inmediata. Este chat solo consulta: no cambia controles ni umbrales.'
        source = 'engine.py · snapshot, señal y última decisión del mercado'
    elif has('short', 'shorts', 'long', 'longs', 'comprar', 'vender'):
        text = 'Un long abre comprando y cierra vendiendo; gana en bruto cuando el precio sube. Un short abre vendiendo y cierra comprando; gana en bruto cuando el precio baja. El neto descuenta comisiones. En este proyecto Spot permite long; Futures permite long y short neuronales. La decisión depende de los umbrales y controles, así que no tienen que alternarse. Todo se ejecuta localmente con capital virtual.'
        source = 'SHORTS.md · simulación de direcciones'
    elif has('mexc', 'reales', 'real', 'datos', 'conexion', 'api', 'paper'):
        text = 'Los precios, velas y especificaciones proceden de endpoints públicos de MEXC mediante REST. Comprueba la fecha de recepción en Vista general. El capital y las ejecuciones son simulados localmente: no se envían al exchange ni a un servidor paper de MEXC. Cuenta real · lectura es opcional e independiente. Sin datos recientes se bloquean nuevas entradas.'
        source = 'market.py y CUENTA_REAL.md'
    elif has('sqlite', 'base', 'tablas', 'persistencia'):
        text = 'SQLite guarda estado/configuración en kv, velas en candles, cotizaciones en quotes, decisiones y ejecuciones en events, versiones en models y trabajos en jobs. Usa transacciones y WAL. Las referencias dentro del JSON de eventos son relaciones lógicas, no claves foráneas declaradas. Descargar respaldo crea una instantánea consistente.'
        source = 'BASE_DATOS_RESUMEN.txt'
    else:
        supported = False
        text = 'No tengo una respuesta verificada para esa pregunta. Soy un asistente local de temas del proyecto, no un modelo de conversación general. Pregunta por las seis entradas, capas/modelo activo, calibración, estado de operaciones, long/short, PnL, MEXC o SQLite. Selecciona el mercado si preguntas por su estado o resultados.'
    return dict(answer=text, source=source, market=market, answered_at=time.time(), supported=supported, suggestions=SUGGESTIONS)
