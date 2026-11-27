# Verificación de API públicas MEXC

Consulta de documentación oficial durante la implementación, 19 de noviembre de 2026 (fecha de sesión en Guatemala). La disponibilidad depende de red/región y puede cambiar; cada consulta fallida queda visible y bloquea entradas.

## Fuentes oficiales consultadas

- Mercado spot sin autenticación: https://www.mexc.com/api-docs/spot-v3/market-data-endpoints
- Especificaciones spot: https://www.mexc.com/api-docs/spot-v3/market-data-endpoints/exchange-information
- Velas spot: https://www.mexc.com/api-docs/spot-v3/market-data-endpoints/klinecandlestick-data
- Libro spot bid/ask: https://www.mexc.com/api-docs/spot-v3/market-data-endpoints/symbol-order-book-ticker
- Mercado futuros sin autenticación: https://www.mexc.com/api-docs/futures/market-endpoints
- Especificaciones de futuros vigentes: https://www.mexc.com/api-docs/futures/market-endpoints/get-contract-info
- Velas futuros: https://www.mexc.com/api-docs/futures/market-endpoints/get-candlestick-data
- Ticker futuros: https://www.mexc.com/api-docs/futures/market-endpoints/get-ticker-contract-market-data

## Rutas implementadas

| Mercado | Host | GET |
|---|---|---|
| Spot | api.mexc.com | /api/v3/exchangeInfo |
| Spot | api.mexc.com | /api/v3/klines |
| Spot | api.mexc.com | /api/v3/ticker/bookTicker |
| Futuros | contract.mexc.com | /api/v1/contract/detail/country |
| Futuros | contract.mexc.com | /api/v1/contract/kline/{symbol} |
| Futuros | contract.mexc.com | /api/v1/contract/ticker |

La documentación histórica de futuros mostraba `/contract/detail`; se implementó la ruta vigente `/contract/detail/country`. No se usa una ruta alternativa para evadir restricciones.

Spot admite 500 velas por petición según documentación; se solicitan bloques de 480 minutos. Futuros admite hasta 2.000 puntos; se utilizan también bloques de 480. La cadencia operativa es muy inferior a los límites publicados. HTTP 403/429 y errores de proveedor se muestran como fallos; no se simula conectividad ni se generan datos sustitutos.

Se verificaron respuestas reales para BTC en ambos mercados: especificaciones, cotización y 30 velas recientes. El primer intento de especificaciones de futuros respondió 403; una comprobación posterior en la misma ruta respondió correctamente. Se descargaron 2.880 velas reales BTC spot. Evidencia completa en `data/verification/live_report.json` y `integration.sqlite`. ETH cuenta con adaptación por símbolo y cobertura del motor compartido; no se afirma que haya sido comprobado con una consulta real durante esta entrega.

Las funciones de envío de órdenes no fueron implementadas ni verificadas porque quedan fuera del alcance autorizado. Toda ejecución es un asiento local.
