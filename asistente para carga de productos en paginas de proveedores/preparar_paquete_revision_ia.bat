@echo off
setlocal

set "ROOT=%~dp0"
set "OUT=%ROOT%paquete_revision_ia"

if exist "%OUT%" rmdir /s /q "%OUT%"
mkdir "%OUT%"
mkdir "%OUT%\docs"
mkdir "%OUT%\app_local"
mkdir "%OUT%\app_local\static"
mkdir "%OUT%\extension"
mkdir "%OUT%\datos"
mkdir "%OUT%\proveedores"
mkdir "%OUT%\evidencia"

copy "%ROOT%docs\CONTEXTO_REVISION_IA.md" "%OUT%\docs\00_CONTEXTO_PARA_REVISION.md" >nul
copy "%ROOT%docs\REVISION_PROVEEDORES_NUEVOS_IA.md" "%OUT%\docs\01_REVISION_PROVEEDORES_NUEVOS.md" >nul
copy "%ROOT%docs\ESTADO_ACTUAL_BUGS_2026_05_01.md" "%OUT%\docs\02_ESTADO_ACTUAL_BUGS.md" >nul
copy "%ROOT%docs\PROMPT_SUGERIDO_PARA_CLAUDE.md" "%OUT%\docs\03_PROMPT_SUGERIDO_PARA_CLAUDE.md" >nul
copy "%ROOT%README.md" "%OUT%\docs\04_README.md" >nul
copy "%ROOT%docs\ARQUITECTURA_MODULO.md" "%OUT%\docs\05_ARQUITECTURA_MODULO.md" >nul
copy "%ROOT%docs\MATCHING_Y_APRENDIZAJE.md" "%OUT%\docs\06_MATCHING_Y_APRENDIZAJE.md" >nul
copy "%ROOT%docs\BASE_CENTRAL_PRODUCTOS.md" "%OUT%\docs\07_BASE_CENTRAL_PRODUCTOS.md" >nul
copy "%ROOT%docs\ENTRADAS_SOPORTADAS.md" "%OUT%\docs\08_ENTRADAS_SOPORTADAS.md" >nul
copy "%ROOT%criticas de revisores.txt" "%OUT%\docs\09_CRITICAS_DE_REVISORES.txt" >nul

copy "%ROOT%datos\proveedores_config.json" "%OUT%\datos\proveedores_config.json" >nul
copy "%ROOT%datos\estado_actualizacion_catalogos.json" "%OUT%\datos\estado_actualizacion_catalogos.json" >nul
copy "%ROOT%datos\equivalencias_proveedores.json" "%OUT%\datos\equivalencias_proveedores.json" >nul
copy "%ROOT%datos\equivalencias_pepino.json" "%OUT%\datos\equivalencias_pepino.json" >nul
copy "%ROOT%datos\equivalencias_pepino_sugeridas.json" "%OUT%\datos\equivalencias_pepino_sugeridas.json" >nul
copy "%ROOT%datos\matcheador_productos.json" "%OUT%\datos\matcheador_productos.json" >nul
copy "%ROOT%datos\catalogo_pepino_aprendido.json" "%OUT%\datos\catalogo_pepino_aprendido.json" >nul
copy "%ROOT%datos\catalogo_bensor-distribuidora_aprendido.json" "%OUT%\datos\catalogo_bensor-distribuidora_aprendido.json" >nul
copy "%ROOT%datos\catalogo_cv-natural_aprendido.json" "%OUT%\datos\catalogo_cv-natural_aprendido.json" >nul
copy "%ROOT%datos\catalogo_nutrerfoods_aprendido.json" "%OUT%\datos\catalogo_nutrerfoods_aprendido.json" >nul
copy "%ROOT%datos\catalogo_almacen-del-celiaco_aprendido.json" "%OUT%\datos\catalogo_almacen-del-celiaco_aprendido.json" >nul
copy "%ROOT%datos\catalogo_zucchi_aprendido.json" "%OUT%\datos\catalogo_zucchi_aprendido.json" >nul
copy "%ROOT%datos\catalogo_buena_vida.json" "%OUT%\datos\catalogo_buena_vida.json" >nul

copy "%ROOT%app_local\server.py" "%OUT%\app_local\server.py" >nul
copy "%ROOT%app_local\matcher_store.py" "%OUT%\app_local\matcher_store.py" >nul
copy "%ROOT%app_local\provider_registry.py" "%OUT%\app_local\provider_registry.py" >nul
copy "%ROOT%app_local\catalog_store.py" "%OUT%\app_local\catalog_store.py" >nul
copy "%ROOT%app_local\dashboard_state.py" "%OUT%\app_local\dashboard_state.py" >nul
copy "%ROOT%app_local\static\app.js" "%OUT%\app_local\static\app.js" >nul
copy "%ROOT%app_local\static\index.html" "%OUT%\app_local\static\index.html" >nul
copy "%ROOT%app_local\static\styles.css" "%OUT%\app_local\static\styles.css" >nul

copy "%ROOT%extension_chrome_buena_vida\manifest.json" "%OUT%\extension\manifest.json" >nul
copy "%ROOT%extension_chrome_buena_vida\background.js" "%OUT%\extension\background.js" >nul
copy "%ROOT%extension_chrome_buena_vida\web-unified-content.js" "%OUT%\extension\web-unified-content.js" >nul
copy "%ROOT%extension_chrome_buena_vida\pepino-content.js" "%OUT%\extension\pepino-content.js" >nul
copy "%ROOT%extension_chrome_buena_vida\pepino-shared.js" "%OUT%\extension\pepino-shared.js" >nul
copy "%ROOT%extension_chrome_buena_vida\pepino-panel.css" "%OUT%\extension\pepino-panel.css" >nul
copy "%ROOT%extension_chrome_buena_vida\INSTALAR.md" "%OUT%\extension\INSTALAR.md" >nul

copy "%ROOT%proveedores\php_api_custom_cv_natural\README.md" "%OUT%\proveedores\cv_natural_README.md" >nul
copy "%ROOT%proveedores\php_api_custom_nutrerfoods\README.md" "%OUT%\proveedores\nutrerfoods_README.md" >nul
copy "%ROOT%proveedores\php_custom_almacen_del_celiaco\README.md" "%OUT%\proveedores\almacen_del_celiaco_README.md" >nul
copy "%ROOT%proveedores\woocommerce_bensor\README.md" "%OUT%\proveedores\bensor_README.md" >nul

copy "%ROOT%distribuidorapepino.com.ar_Archive [26-04-30 18-51-01].har" "%OUT%\evidencia\pepino_archive.har" >nul
copy "%ROOT%www.cvnatural.com_Archive [26-04-30 18-59-00].har" "%OUT%\evidencia\cvnatural.har" >nul
copy "%ROOT%CV Natural.html" "%OUT%\evidencia\cvnatural_buscar_snapshot.html" >nul
copy "%ROOT%nutrerfoods.com.har" "%OUT%\evidencia\nutrerfoods.har" >nul
copy "%ROOT%nutrerfoods.com_Archive [26-04-30 18-45-55].har" "%OUT%\evidencia\nutrerfoods_archive.har" >nul
copy "%ROOT%bensordistribuidora.com.ar_Archive [26-04-30 18-38-43].har" "%OUT%\evidencia\bensor.har" >nul
copy "%ROOT%tienda.almacendelceliaco.com.ar_Archive [26-04-30 18-28-43].har" "%OUT%\evidencia\almacen_del_celiaco.har" >nul
if exist "C:\Users\Usuario\Downloads\distribuidorapepino.com.ar.har" copy "C:\Users\Usuario\Downloads\distribuidorapepino.com.ar.har" "%OUT%\evidencia\pepino_descargas.har" >nul
if exist "C:\Users\Usuario\Desktop\consejos codico asistente prov.txt" copy "C:\Users\Usuario\Desktop\consejos codico asistente prov.txt" "%OUT%\docs\10_NOTA_DEL_USUARIO_SOBRE_REVISION.txt" >nul

echo.
echo Paquete creado:
echo %OUT%
echo.
echo Archivos incluidos:
dir /b /s "%OUT%"
echo.
echo No se copiaron .env ni credenciales.
pause
