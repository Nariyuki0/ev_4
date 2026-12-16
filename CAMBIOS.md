# Cambios al código (hechos con apoyo de IA: Claude)

Revísenlos antes de entregar: en la defensa deben poder explicar cada uno.

| Cambio | Riesgo o problema que corrige | Dónde | Criterio |
|---|---|---|---|
| `EstadoReserva` como `Enum` | El diagrama lo pedía y el estado era texto libre | modelos.py, base_datos.py | G.13 |
| Bloqueo de 5 minutos tras 3 fallos, guardado en la BD | Intentos ilimitados volviendo al menú (fuerza bruta) | base_datos.py, main.py | G.17, G.18 |
| Hash señuelo si el RUT no existe | El tiempo de respuesta delataba qué RUT existen | main.py | G.18 |
| Contraseña limitada a 72 bytes | bcrypt puede fallar o truncar con claves más largas | validaciones.py, main.py | G.18 |
| Cupo descontado de forma atómica, en una transacción | Dos sesiones podían vender el último cupo; reservas a medias | modelos.py, base_datos.py | G.14 |
| Restricciones CHECK en cupos y estado | Valores inválidos en la BD | base_datos.py | I.19 |
| IDs solo con dígitos y largo acotado | Entradas como `²` o números enormes cerraban el programa | validaciones.py | G.15 |
| Fechas: nacimiento en el pasado, paquete nuevo desde hoy | Se aceptaban fechas imposibles | validaciones.py, main.py | RNF-01 |
| Menú admin exige sesión activa | Control de rol más estricto | main.py | RNF-04 |
| Muestra el costo calculado antes de permitir ajustarlo; datos de prueba sin precio manual | Precio distinto a la suma de destinos | main.py | RF-07 |

## Límites que siguen existiendo
- Solo la contraseña está protegida (hash); el resto de los datos personales queda en texto plano.
- El bloqueo permite que alguien bloquee a otro usuario si conoce su RUT.
- El registro avisa si un RUT o correo ya existe.

## Ejecutar
    pip install -r requirements.txt
    python main.py

Antes de la primera ejecución, borren el `viajes_aventura.db` antiguo. La base se crea sola.

Usuarios de prueba: admin `11111111-1` / `Admin1234`, cliente `12345678-5` / `Cliente1234`.
