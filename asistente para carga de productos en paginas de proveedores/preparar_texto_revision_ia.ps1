$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $root 'paquete_revision_ia_texto'
$partsDir = Join-Path $out 'partes'
$splitDir = Join-Path $out 'bloques_para_pegar'
$enc = New-Object System.Text.UTF8Encoding($false)

if (Test-Path -LiteralPath $out) {
    Remove-Item -LiteralPath $out -Recurse -Force
}

New-Item -ItemType Directory -Path $out | Out-Null
New-Item -ItemType Directory -Path $partsDir | Out-Null
New-Item -ItemType Directory -Path $splitDir | Out-Null

$files = @(
    @{ Label = 'docs/00_CONTEXTO_PARA_REVISION.md'; Path = (Join-Path $root 'docs\CONTEXTO_REVISION_IA.md') },
    @{ Label = 'docs/01_REVISION_PROVEEDORES_NUEVOS.md'; Path = (Join-Path $root 'docs\REVISION_PROVEEDORES_NUEVOS_IA.md') },
    @{ Label = 'docs/02_ESTADO_ACTUAL_BUGS.md'; Path = (Join-Path $root 'docs\ESTADO_ACTUAL_BUGS_2026_05_01.md') },
    @{ Label = 'docs/03_PROMPT_SUGERIDO_PARA_CLAUDE.md'; Path = (Join-Path $root 'docs\PROMPT_SUGERIDO_PARA_CLAUDE.md') },
    @{ Label = 'docs/04_README.md'; Path = (Join-Path $root 'README.md') },
    @{ Label = 'docs/05_ARQUITECTURA_MODULO.md'; Path = (Join-Path $root 'docs\ARQUITECTURA_MODULO.md') },
    @{ Label = 'docs/06_MATCHING_Y_APRENDIZAJE.md'; Path = (Join-Path $root 'docs\MATCHING_Y_APRENDIZAJE.md') },
    @{ Label = 'docs/07_BASE_CENTRAL_PRODUCTOS.md'; Path = (Join-Path $root 'docs\BASE_CENTRAL_PRODUCTOS.md') },
    @{ Label = 'docs/08_ENTRADAS_SOPORTADAS.md'; Path = (Join-Path $root 'docs\ENTRADAS_SOPORTADAS.md') },
    @{ Label = 'docs/09_CRITICAS_DE_REVISORES.txt'; Path = (Join-Path $root 'criticas de revisores.txt') },
    @{ Label = 'datos/proveedores_config.json'; Path = (Join-Path $root 'datos\proveedores_config.json') },
    @{ Label = 'datos/estado_actualizacion_catalogos.json'; Path = (Join-Path $root 'datos\estado_actualizacion_catalogos.json') },
    @{ Label = 'datos/equivalencias_proveedores.json'; Path = (Join-Path $root 'datos\equivalencias_proveedores.json') },
    @{ Label = 'datos/equivalencias_pepino.json'; Path = (Join-Path $root 'datos\equivalencias_pepino.json') },
    @{ Label = 'datos/equivalencias_pepino_sugeridas.json'; Path = (Join-Path $root 'datos\equivalencias_pepino_sugeridas.json') },
    @{ Label = 'datos/matcheador_productos.json'; Path = (Join-Path $root 'datos\matcheador_productos.json') },
    @{ Label = 'datos/catalogo_pepino_aprendido.json'; Path = (Join-Path $root 'datos\catalogo_pepino_aprendido.json') },
    @{ Label = 'datos/catalogo_bensor-distribuidora_aprendido.json'; Path = (Join-Path $root 'datos\catalogo_bensor-distribuidora_aprendido.json') },
    @{ Label = 'datos/catalogo_cv-natural_aprendido.json'; Path = (Join-Path $root 'datos\catalogo_cv-natural_aprendido.json') },
    @{ Label = 'datos/catalogo_nutrerfoods_aprendido.json'; Path = (Join-Path $root 'datos\catalogo_nutrerfoods_aprendido.json') },
    @{ Label = 'datos/catalogo_almacen-del-celiaco_aprendido.json'; Path = (Join-Path $root 'datos\catalogo_almacen-del-celiaco_aprendido.json') },
    @{ Label = 'datos/catalogo_zucchi_aprendido.json'; Path = (Join-Path $root 'datos\catalogo_zucchi_aprendido.json') },
    @{ Label = 'datos/catalogo_buena_vida.json'; Path = (Join-Path $root 'datos\catalogo_buena_vida.json') },
    @{ Label = 'app_local/server.py'; Path = (Join-Path $root 'app_local\server.py') },
    @{ Label = 'app_local/matcher_store.py'; Path = (Join-Path $root 'app_local\matcher_store.py') },
    @{ Label = 'app_local/provider_registry.py'; Path = (Join-Path $root 'app_local\provider_registry.py') },
    @{ Label = 'app_local/catalog_store.py'; Path = (Join-Path $root 'app_local\catalog_store.py') },
    @{ Label = 'app_local/dashboard_state.py'; Path = (Join-Path $root 'app_local\dashboard_state.py') },
    @{ Label = 'app_local/static/app.js'; Path = (Join-Path $root 'app_local\static\app.js') },
    @{ Label = 'app_local/static/index.html'; Path = (Join-Path $root 'app_local\static\index.html') },
    @{ Label = 'app_local/static/styles.css'; Path = (Join-Path $root 'app_local\static\styles.css') },
    @{ Label = 'extension/manifest.json'; Path = (Join-Path $root 'extension_chrome_buena_vida\manifest.json') },
    @{ Label = 'extension/background.js'; Path = (Join-Path $root 'extension_chrome_buena_vida\background.js') },
    @{ Label = 'extension/web-unified-content.js'; Path = (Join-Path $root 'extension_chrome_buena_vida\web-unified-content.js') },
    @{ Label = 'extension/pepino-content.js'; Path = (Join-Path $root 'extension_chrome_buena_vida\pepino-content.js') },
    @{ Label = 'extension/pepino-shared.js'; Path = (Join-Path $root 'extension_chrome_buena_vida\pepino-shared.js') },
    @{ Label = 'extension/pepino-panel.css'; Path = (Join-Path $root 'extension_chrome_buena_vida\pepino-panel.css') },
    @{ Label = 'extension/INSTALAR.md'; Path = (Join-Path $root 'extension_chrome_buena_vida\INSTALAR.md') },
    @{ Label = 'proveedores/cv_natural_README.md'; Path = (Join-Path $root 'proveedores\php_api_custom_cv_natural\README.md') },
    @{ Label = 'proveedores/nutrerfoods_README.md'; Path = (Join-Path $root 'proveedores\php_api_custom_nutrerfoods\README.md') },
    @{ Label = 'proveedores/almacen_del_celiaco_README.md'; Path = (Join-Path $root 'proveedores\php_custom_almacen_del_celiaco\README.md') },
    @{ Label = 'proveedores/bensor_README.md'; Path = (Join-Path $root 'proveedores\woocommerce_bensor\README.md') },
    @{ Label = 'evidencia/pepino_archive.har'; Path = (Join-Path $root 'distribuidorapepino.com.ar_Archive [26-04-30 18-51-01].har') },
    @{ Label = 'evidencia/cvnatural.har'; Path = (Join-Path $root 'www.cvnatural.com_Archive [26-04-30 18-59-00].har') },
    @{ Label = 'evidencia/cvnatural_buscar_snapshot.html'; Path = (Join-Path $root 'CV Natural.html') },
    @{ Label = 'evidencia/nutrerfoods.har'; Path = (Join-Path $root 'nutrerfoods.com.har') },
    @{ Label = 'evidencia/nutrerfoods_archive.har'; Path = (Join-Path $root 'nutrerfoods.com_Archive [26-04-30 18-45-55].har') },
    @{ Label = 'evidencia/bensor.har'; Path = (Join-Path $root 'bensordistribuidora.com.ar_Archive [26-04-30 18-38-43].har') },
    @{ Label = 'evidencia/almacen_del_celiaco.har'; Path = (Join-Path $root 'tienda.almacendelceliaco.com.ar_Archive [26-04-30 18-28-43].har') },
    @{ Label = 'evidencia/pepino_descargas.har'; Path = 'C:\Users\Usuario\Downloads\distribuidorapepino.com.ar.har' },
    @{ Label = 'docs/10_NOTA_DEL_USUARIO_SOBRE_REVISION.txt'; Path = 'C:\Users\Usuario\Desktop\consejos codico asistente prov.txt' }
)

$index = New-Object System.Collections.Generic.List[string]
$master = New-Object System.Collections.Generic.List[string]
$master.Add('REVISION IA - EXPORT COMPLETO A TEXTO')
$master.Add('Generado: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
$master.Add('Raiz: ' + $root)
$master.Add('')

$chunk = 1

foreach ($file in $files) {
    if (-not (Test-Path -LiteralPath $file.Path)) {
        continue
    }

    $content = [System.IO.File]::ReadAllText($file.Path)
    $headerLines = @(
        ('=' * 100),
        ('ARCHIVO: ' + $file.Label),
        ('RUTA REAL: ' + $file.Path),
        ('=' * 100),
        ''
    )
    $footerLines = @(
        '',
        ('-' * 100),
        'FIN DE ARCHIVO',
        ('-' * 100),
        ''
    )

    $block = ($headerLines -join [Environment]::NewLine) +
        $content +
        ([Environment]::NewLine + ($footerLines -join [Environment]::NewLine))

    $invalid = [System.IO.Path]::GetInvalidFileNameChars() + [char]' '
    $safeChars = foreach ($ch in $file.Label.ToCharArray()) {
        if ($invalid -contains $ch) { '_' } else { $ch }
    }
    $safeName = (-join $safeChars) -replace '_+', '_'
    $partName = ('{0:D2}_{1}.txt' -f $chunk, $safeName)
    $partPath = Join-Path $partsDir $partName

    [System.IO.File]::WriteAllText($partPath, $block, $enc)
    $index.Add(('{0:D2} | {1} | {2}' -f $chunk, $file.Label, $partName))
    $master.AddRange(($block -split "`r?`n"))
    $chunk++
}

$index.Insert(0, 'INDICE DE ARCHIVOS EXPORTADOS')
$index.Insert(1, 'Generado: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
$index.Insert(2, '')

$indexPath = Join-Path $out 'indice.txt'
$masterPath = Join-Path $out 'todo_en_un_texto.txt'

[System.IO.File]::WriteAllLines($indexPath, $index, $enc)
[System.IO.File]::WriteAllLines($masterPath, $master, $enc)

$allText = [System.IO.File]::ReadAllText($masterPath)
$maxChars = 120000
$offset = 0
$piece = 1

while ($offset -lt $allText.Length) {
    $length = [Math]::Min($maxChars, $allText.Length - $offset)
    $slice = $allText.Substring($offset, $length)
    $slicePath = Join-Path $splitDir ('bloque_{0:D3}.txt' -f $piece)
    [System.IO.File]::WriteAllText($slicePath, $slice, $enc)
    $offset += $length
    $piece++
}

Write-Host ''
Write-Host 'Export de texto creado en:'
Write-Host $out
Write-Host ''
Write-Host 'Archivo completo:'
Write-Host $masterPath
Write-Host ''
Write-Host 'Indice:'
Write-Host $indexPath
Write-Host ''
Write-Host 'Partes individuales:'
Write-Host $partsDir
Write-Host ''
Write-Host 'Bloques para pegar en modelos con limite:'
Write-Host $splitDir
