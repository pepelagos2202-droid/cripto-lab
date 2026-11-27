# MEXC: cuenta real, solo lectura

La nueva pestaña **Cuenta real · lectura** consulta órdenes spot abiertas y órdenes ordinarias/posiciones abiertas de futuros. No modifica la cuenta ni comparte datos con el motor de simulación. Spot no se presenta como posiciones long/short.

1. En MEXC, abre la gestión de API de tu cuenta.
2. Crea claves exclusivamente de lectura: spot `SPOT_DEAL_READ`; futuros permiso de consultar detalles de órdenes/posiciones (`View Order Details`). No habilites negociación, transferencias ni retiros. El cliente solo contiene tres rutas GET permitidas, pero eso no sustituye configurar correctamente los permisos de la clave.
3. Introduce API Key y Secret en el formulario LOCAL del dashboard. No introduzcas tu contraseña de MEXC ni envíes los secretos al chat. Si utilizas restricciones IP, la IP autorizada debe corresponder a la salida pública de esta computadora.
4. Selecciona Spot y conecta; luego selecciona Futuros y conecta su clave. Puede ser la misma si tiene ambos permisos de lectura. Configurar un mercado conserva el otro.
5. Consulta las tablas. Un rechazo por permisos, IP, tiempo o disponibilidad aparece como error; no se interpreta como cero órdenes.
6. Usa «Desconectar y olvidar claves» para eliminar las referencias de la sesión. Las claves no se escriben en disco, registros ni respaldos; no se devuelven al navegador en respuestas API. Se mantienen en memoria del proceso mientras dura la sesión. Reiniciar el servidor elimina las sesiones. No existe almacenamiento cifrado persistente de claves en esta versión.

Las consultas se realizan mientras está abierta la pestaña y usan caché de 20 segundos. Las credenciales se asocian a la sesión local, no al estado compartido del simulador. El reloj del equipo debe estar sincronizado. No se siguen redirecciones HTTP que puedan reenviar credenciales a otros hosts.

Alcance pendiente: saldos spot, historial de ejecuciones, órdenes condicionales/planificadas, TP/SL y trailing. Los listados ordinarios no deben considerarse un inventario completo de órdenes especiales. Futuros pagina hasta 2.000 órdenes; excederlo muestra un error de listado incompleto. No se ha verificado una cuenta real ni se ha hecho revisión visual de esta pestaña. La réplica visual de la terminal de referencia sigue pendiente.

Verificación: 52 pruebas Python aprobadas, seis específicas del cliente privado (firmas, GET/lista cerrada, paginación, tratamiento de errores y ausencia de claves en resultados). Sintaxis JS comprobada. Evidencia: `evidence/private-tests.txt`. Esto no sustituye una prueba autenticada real.

Documentación oficial consultada el 20/11/2026:
- https://www.mexc.com/api-docs/spot-v3/spot-account-trade/current-open-orders
- https://www.mexc.com/api-docs/futures/integration-guide
- https://www.mexc.com/api-docs/futures/account-and-trading-endpoints/get-current-orders
- https://www.mexc.co/api-docs/futures/account-and-trading-endpoints/get-open-positions

El dominio privado vigente usado es `https://api.mexc.com`, con firmas diferentes para spot y futuros. No se solicita ni utiliza un token de sesión web de MEXC.
