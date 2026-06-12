# Sistema de Pedidos - Buena Vida

## Que hace

Aplicacion de escritorio para gestionar y generar pedidos semanales a proveedores
de los locales "Buena Vida" (dos sucursales: San Jorge y El Trebol).

Flujo principal:
1. Lee stock actual desde Google Sheets (o Excel local como fallback)
2. Sincroniza stock real y costos desde API de Dux (ERP)
3. Calcula faltantes: compara stock real vs stock ideal por producto y localidad
4. Genera un archivo Excel por proveedor con los productos a pedir
5. Sube los archivos a Google Drive (carpeta organizada por localidad, semana y fecha)
6. Abre WhatsApp Web con mensaje pre-cargado para cada proveedor

---

## Tecnologias

| Componente | Tecnologia |
|---|---|
| UI | Python Tkinter (desktop, no web) |
| Logica y datos | pandas, openpyxl |
| ERP | API REST de Dux Software (`erp.duxsoftware.com.ar`) |
| Nube | Google Drive API v3 + gspread (Sheets) |
| Credenciales Drive | Service account JSON (`glass-setting-490410-q4-e3bf92bb93bb.json`) |
| Token Dux | Archivo `.env` local (`DUX_TOKEN=...`) |
| Dependencias extra | requests, threading, unicodedata |

---

## Estructura del proyecto

```
app local/
  app_buena_vida_v4_13.py       <- script principal ACTUAL (3475 lineas)
  stock_v3.xlsx                 <- archivo local de stock (fallback si Drive falla)
  .env                          <- token Dux (no commitear)
  glass-setting-490410-(...).json  <- credenciales Google (no commitear)
  templates/                    <- HTML de version Flask antigua (no se usan)
  uploads/                      <- stock.xlsx de version antigua
  scripts versiones anteriores/ <- archivo de versiones v2_1 a v3_1 (no activos)
  BASE DE DATOS DE VENTAS HISTORICAS Y CLIENTES/  <- XLS exportados de Dux
  pedidos San Jorge - 2026-03-18/  <- pedidos generados en corridas anteriores
  pedidos El Trebol - 2026-03-18/
  dux_api_data.json             <- cache de respuesta Dux (exploracion)
  __pycache__/
```

---

## Tabs de la aplicacion (Tkinter Notebook)

| Tab | Nombre en UI | Funcion |
|---|---|---|
| 1 | Generar pedidos | Flujo principal: selecciona localidad/semana, calcula faltantes, genera Excel, sube a Drive, envia por WhatsApp |
| 2 | Control rapido stock | Muestra faltantes por proveedor sin generar pedido |
| 3 | Sincronizar con Dux | Importa stock real y costos desde API Dux, actualiza Google Sheets |
| 4 | Pedido extraordinario | Genera pedido fuera del ciclo semanal |
| 5 | Productos sin datos | Lista productos con proveedor, stock ideal o codigo faltante |
| 6 | Base historica | Consulta ventas historicas desde XLS exportados de Dux |

---

## Google Sheets (archivo central de datos)

File ID: `1Isz4MZANJNHm_NUhZH2VTuyENli8LUXykWdSL_-oO0I`

Hojas esperadas:
- `Stock real y codigos de product` - codigos, stock real por localidad, costo Dux
- `Stock` - stock ideal por localidad, proveedor, semana de pedido
- `proveedores datos` - nombre, WhatsApp, datos de contacto

---

## Depositos Dux

| Constante | ID | Localidad |
|---|---|---|
| `DUX_DEPOSITO_SAN_JORGE` | 10752 | San Jorge |
| `DUX_DEPOSITO_EL_TREBOL` | 10754 | El Trebol |
| `DUX_DEPOSITO_DISTRIB` | 12755 | Distribuidora |

---

## Estado actual (mayo 2026)

- Version activa: `v4_13.py`
- Funcional: si, se usa en produccion
- Control de versiones: manual (nombre de archivo con numero). Sin git.
- Problema principal: script monolitico de 3475 lineas. UI, logica de negocio, integraciones y helpers todos en un solo archivo.
- Acumulacion de versiones: 24+ archivos de versiones anteriores en el directorio.
- Encoding: el archivo tiene caracteres mal codificados en comentarios (UTF-8 leido como latin-1), no afecta funcionalidad pero ensucia el codigo.
- Los templates HTML en `templates/` son residuo de una version Flask (v2/v3) que fue abandonada.

---

## Proximos pasos posibles

- Separar logica en modulos: `drive.py`, `dux.py`, `pedidos.py`, `ui/`
- Agregar git para control de versiones real (eliminar versionado por nombre)
- Mover `.env` y JSON de credenciales fuera del directorio de trabajo
- Limpiar versiones anteriores del directorio activo
