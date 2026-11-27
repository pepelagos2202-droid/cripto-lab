# Redes con una y dos capas ocultas

Investigación permite elegir la arquitectura antes de entrenar:

- Clásica: 6 → 8 → 1, formato original compatible con los modelos existentes.
- Multicapa: 6 → 16 → 8 → 1, dos capas ocultas tanh y salida sigmoide.

Cada candidato se entrena desde pesos nuevos, con semilla 42. No se transfieren
los pesos ni el calibrador del modelo anterior. La nueva versión guarda todas
las matrices, sesgos, arquitectura, normalización, épocas, métricas, periodos
y archivos de datos usados. No cambia automáticamente la política activa.

El entrenamiento multicapa propaga el error por todas las capas usando
gradientes calculados antes de actualizar los pesos. Conserva las 35 épocas,
tasa 0.015, regularización L2 0.001 y selección de época por pérdida de
validación. Normalización ajustada únicamente con entrenamiento. El conjunto
de prueba no selecciona pesos ni época. Se excluyen los bloques reservados
de experimentos anteriores, también los de calibración.

Las versiones se comparan con cuidado: diferentes periodos de prueba no son
una comparación directa entre arquitecturas. La referencia de frecuencia base
y momentum del informe usa el mismo bloque que el candidato. La comparación
con un modelo activo en validación solo se incluye si todo el periodo es
posterior a sus bloques de entrenamiento, validación, prueba y calibración.
Más capas no implican mejora, más operaciones ni rentabilidad.

Para usar una versión nueva, revisa sus métricas y pulsa **Usar este modelo**
en su mercado. La vista Red neuronal muestra todas las capas de la última
inferencia de la versión activa, y distingue salida original y calibrada.
Los modelos antiguos y los registros anteriores siguen siendo compatibles.

Pruebas: gradientes por diferencias finitas en las tres matrices y sus sesgos;
actualización de todas las capas; invariancia de pesos ante cambios exclusivos
de etiquetas de prueba; persistencia JSON; compatibilidad con la red antigua
y calibración; selección de arquitectura y trazado de ambas capas ocultas.
