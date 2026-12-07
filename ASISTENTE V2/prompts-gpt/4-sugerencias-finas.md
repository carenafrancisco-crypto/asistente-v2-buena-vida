# Tarea 4: afinar las sugerencias de planillas

Rama: seguir en `gpt/planillas`, pero primero traer lo nuevo de main (`git merge origin/main`; ya tiene tus tareas 1-3).
Mismas reglas: commit + push por paso, nunca a main, nunca merge a main, solo `app web/app/services/planillas/llenar.py`
y `app web/tests/test_planillas.py`, solo ASCII.

Probado con las planillas reales: Tahona 221 de 230 con sugerencia, Vitalia 65 de 90, casi todas bien. Quedan estos errores
reales; arreglarlos sin empeorar los aciertos:
1. Tamano distinto: "MIX ANDES X100G" -> "Mix de los andes 1000 g". Si los dos nombres tienen medida del mismo tipo (peso o
   volumen) y no coinciden, restar puntos (que un candidato con la medida correcta gane; si ninguno la tiene, se puede sugerir
   igual pero con menos puntaje).
2. Palabras opuestas: "MACROBIOTICA SIN SAL GALLETAS DE ARROZ" -> "Macrobiotica con sal". "sin"/"con" estan como relleno; si
   uno dice "sin X" y el otro "con X" (misma X), restar fuerte. Igual para "sin azucar"/"con azucar" y "sin tacc".
3. Sabor distinto: "KIBAR BARRA PROTEICA COCO" -> "Barrita Proteica Natural Cafe Con Leche". Si el nombre nuestro tiene una
   palabra util que el candidato no tiene y es la que distingue entre varios candidatos parecidos (todos comparten "barra
   proteica"), preferir el que la tiene; si ninguno la tiene, no sugerir.
4. Agregar `"motivo"` a cada candidato: texto corto de por que se sugiere ("mismas palabras: aldana, pan, rallado; mismo
   tamano 380 g") para que la persona que confirma lo vea.
Tests con estos ejemplos (armados en el test, sin internet) y los aciertos de antes siguen pasando.
Al terminar: commits y resultado de `cd "app web" && python -m pytest -q`. No hagas merge a main.
