# Diagnóstico de rechazo privado de futuros

La clave figura Normal y con 90 días de validez en la interfaz de MEXC, pero el servicio de futuros responde HTTP 401/código 402. No se ha demostrado la causa raíz. No declarar resuelta la autenticación ni recomendar ampliar permisos de negociación/retiros.

Ejecutar `diagnosticar_mexc.bat` localmente. Introducir API Key y Secret mediante entrada oculta. Se utiliza la misma pareja para tres consultas separadas: órdenes spot, órdenes ordinarias de futuros y posiciones de futuros. No usa ni modifica el estado del simulador, no envía órdenes y no guarda credenciales. Informe seguro: `evidence/account-diagnostic.json`.

Si spot funciona y ambas consultas de futuros devuelven 402, contactar al soporte oficial desde la cuenta MEXC y adjuntar el informe sin secretos:

> Mi clave API aparece Normal y con vigencia restante. Con la misma API Key/Secret, la consulta GET /api/v3/openOrders funciona, pero las consultas GET /api/v1/private/order/list/open_orders y GET /api/v1/private/position/open_positions en https://api.mexc.com devuelven HTTP 401/código 402. Tengo habilitado View Order Details en Spot y Futures. Se firma con HMAC-SHA256 y hora pública de MEXC. Solicito verificar que esta clave está habilitada y reconocida por el servicio de futuros. No necesito permisos de negociación ni retiros.

Adaptar el mensaje si solo falla una ruta. No adjuntar claves, Secret, URLs firmadas ni encabezados de autenticación. No usar tokens de sesión web o dominios alternativos para eludir el rechazo.

Revisión técnica: el cliente vigente coincide en composición de firma para estos parámetros con https://github.com/mexcdevelop/mexc-api-demo/blob/main/python/futures/api/src/mexc_client.py . El ejemplo usa otro dominio, pero la documentación y anuncio vigente indican api.mexc.com; se conserva esa dirección:
https://www.mexc.com/api-docs/futures/integration-guide
https://www.mexc.com/announcements/article/futures-api-access-domain-update-17827791532974

Prueba autenticada pendiente de ejecución local del usuario; pruebas del diagnóstico usan respuestas sustitutas identificadas y no validan credenciales reales.
