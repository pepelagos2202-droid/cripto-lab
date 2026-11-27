# Calibración experimental

En Investigación, selecciona el mercado con política neuronal activa y pulsa
**Calibrar modelo activo**. El trabajo crea una nueva versión; no la activa.
Su tarjeta presenta Brier, pérdida logarítmica y frecuencias por intervalos.
La evaluación puede empeorar: ajustar un calibrador no garantiza mejora.

Se ajusta una regresión logística sobre el logit original (pendiente e
intercepto, optimizador fijo y regularización L2 de pendiente 0.001).
Se conserva la red original y el umbral de decisión 0.60.
La inferencia y el backtest usan la corrección solo al seleccionar esa versión.
La visualización de la red distingue su salida original de la corregida.

Los ejemplos deben ser posteriores al entrenamiento, validación y prueba del
modelo original. Se excluyen todos los bloques reservados previamente. Las
etiquetas abarcan cinco minutos y no se solapan entre ejemplos seleccionados;
las ventanas de variables tampoco se solapan entre ajuste y prueba posterior.
Se exigen al menos 100 ejemplos por bloque y 20 de cada clase por bloque.
Estos mínimos son operativos, no una garantía de precisión estadística.
No se ajustan parámetros ni se elige un método usando las etiquetas de prueba.
Ambos bloques se reservan para impedir su uso en futuros entrenamientos.

El resultado se guarda con el modelo padre, parámetros, periodos, tiempos de
ejemplos, hash del conjunto, métricas y datos reproducibles. Los modelos viejos
sin calibrador siguen funcionando. La prueba es histórica fuera de muestra,
no una colección de predicciones registradas en vivo. Las dependencias
temporales, los pocos ejemplos por intervalo y los cambios de mercado limitan
las conclusiones. Brier y pérdida logarítmica no miden exclusivamente calibración.

Referencia metodológica:
https://scikit-learn.org/stable/modules/calibration.html
