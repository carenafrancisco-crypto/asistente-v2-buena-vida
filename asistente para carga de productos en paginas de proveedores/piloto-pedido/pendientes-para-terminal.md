# Pendientes para terminal

Lo que el piloto no pudo resolver solo y necesita que alguien meta mano al codigo.
Lo escribe el piloto al final de cada corrida. Se trabaja despues con Claude Code.

Formato por entrada: que paso, que intente, que hace falta.

---

## Abierto

### P-001 - El endpoint de equivalencias no verifica la evidencia, confia en quien llama

**Que pasa:** `assign_manual_equivalence` (`app_local/server.py`) acepta un nombre y una URL
"override" sin chequear nada contra una pagina real. Hoy esa puerta esta pensada para que la
abra Tati a mano, donde la confianza esta justificada. Un piloto autonomo que se auto-evalua
la evidencia puede grabar cualquier cosa.

**Que hace falta:** que el servidor exija, cuando quien llama NO es Tati, o bien un match real
de catalogo (`lookup.found == true`), o bien un campo de evidencia (URL leida + nombre + pack +
precio) que el servidor pueda cotejar antes de escribir. Toca `server.py` y `matcher_store.py`.

**Bloquea:** el punto 5 de la spec (que el piloto confirme equivalencias solo). Hasta que esto
exista, el piloto propone y Tati confirma.

---

## Resuelto

_(se mueven aca con la fecha y el commit que lo arreglo)_
