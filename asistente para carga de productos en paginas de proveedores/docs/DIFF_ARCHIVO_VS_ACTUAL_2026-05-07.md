# Diff archivo vs actual - 2026-05-07

Verificacion realizada como parte de Fase 0 (red de seguridad). Solo lectura + hash comparison.

## Backup creado

- Carpeta: `_backup_datos_2026-05-07/`
- Fecha: 2026-05-07
- Contenido: copia completa de `datos/` al momento de la verificacion (24 archivos).

## Comparacion datos archivados vs datos actuales

Archivos en `_archivo_limpieza_2026-05-07/paquetes_revision/paquete_revision_ia/datos/`:

| Archivo | Resultado | Bytes archivado | Bytes actual |
|---|---|---|---|
| equivalencias_pepino.json | IDENTICO | 810 | 810 |
| catalogo_pepino_aprendido.json | IDENTICO | 985807 | 985807 |
| catalogo_buena_vida.json | IDENTICO | 596562 | 596562 |
| equivalencias_pepino_sugeridas.json | IDENTICO | 225941 | 225941 |

Conclusion: la carpeta de limpieza no contiene datos unicos. Es seguro dejar de consultar esos archivos archivados. No borrar sin decision explicita de Tati.

## Comparacion docs archivados vs docs actuales

Archivos en `_archivo_limpieza_2026-05-07/paquetes_revision/paquete_revision_ia/docs/`:

| Archivo archivado | Archivo actual | Resultado | Bytes archivado | Bytes actual |
|---|---|---|---|---|
| 08_ENTRADAS_SOPORTADAS.md | docs/ENTRADAS_SOPORTADAS.md | IDENTICO | 1918 | 1918 |
| 05_ARQUITECTURA_MODULO.md | docs/ARQUITECTURA_MODULO.md | IDENTICO | 4638 | 4638 |
| 09_CRITICAS_DE_REVISORES.txt | criticas de revisores.txt (raiz) | IDENTICO | 15606 | 15606 |

Conclusion: no hay docs unicos en archivo. Actuales son version definitiva.

## Estado de la zona sagrada datos/

24 archivos en `datos/`. Todos copiados a `_backup_datos_2026-05-07/` antes de cualquier cambio futuro.

Archivos criticos (no mover, no renombrar, no editar sin snapshot previo):
- equivalencias_pepino.json
- equivalencias_pepino_sugeridas.json
- equivalencias_proveedores.json
- catalogo_buena_vida.json
- catalogo_pepino_aprendido.json
- catalogo_babka_aprendido.json
- catalogo_qtv_aprendido.json
- catalogo_conscienciav_aprendido.json
- catalogo_zucchi_aprendido.json
- catalogo_cv-natural_aprendido.json
- catalogo_almacen-del-celiaco_aprendido.json
- catalogo_bensor-distribuidora_aprendido.json
- catalogo_nutrerfoods_aprendido.json
- catalogo_pepino_extraido.json
- matches_pepino_sugeridos.json
- matches_pepino_catalogo_completo.json
- matcheador_productos.json
- proveedores_config.json
- sesion_dashboard_asistente.json
- estado_actualizacion_catalogos.json

Archivos de sesion/runtime (regenerables pero no borrar sin confirmar):
- pedido_actual_asistente.json
- pedido_pepino_generado.json
- pedido_pepino_para_panel.txt
- server_runtime.json
