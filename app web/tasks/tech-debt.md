# Deuda tecnica

## 2026-12-05 - La local mezcla productos con el mismo CODIGO
- Donde: `../app local/app_buena_vida_v4_17.py`, pantallas de pedido semanal, urgentes y puntual.
  Tildes, cantidades y proveedor elegido se guardan por CODIGO (`checks[key][codigo]`,
  `prov_override[codigo]`, `df.loc[df["CODIGO"] == cod]`, `isin(cods)`). Si dos filas de Stock
  tienen el mismo codigo, cambiar la cantidad de una cambia la otra y una puede caer en el pedido
  del otro proveedor. La web trata cada fila aparte (da bien).
- Por que no se arreglo: hoy la planilla no tiene codigos repetidos (se limpiaron el 2026-12-05) y
  el arreglo toca 6 metodos de la pantalla que Tati usa todos los dias. Los codigos vienen de Dux
  y el sync nunca crea repetidos; aparecieron por codigos que perdieron los ceros de adelante.
- Mitigacion pendiente: el chequeo de salud de la web (ROADMAP, huecos punto 2) debe avisar si hay
  codigos repetidos. El comparador lo detecta (casos armados con codigos repetidos dan rojo).

## 2026-12-06 - "Productos sin datos" de la local compara el proveedor sin normalizar
`_cargar_sin_datos` (app local v4.17) arma `proveedores_lista` con los nombres crudos y
`motivos_producto_incompleto` busca `normalizar_proveedor(proveedor)` en esa lista. Un proveedor
escrito "X S.A." o con acentos sale "Proveedor no registrado" aunque exista. La web compara
normalizado (igual que el aviso del pedido semanal). Arreglo en la local: normalizar la lista.
