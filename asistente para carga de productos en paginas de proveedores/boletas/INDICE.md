# Papeles de reposicion - lo que mandaron los distribuidores

Las fotos estan en `boletas/fotos/` (no van al repo, pesan 52 MB). Esta tabla es el indice:
un renglon por papel, para encontrarlo sin abrir las fotos de a una.

Lo que entra a Dux es **lo que dice el papel**, no lo que decia el pedido. A veces mandan
menos, a veces mandan lo que hay.

Cargado el 2026-10-19 con las 20 fotos que mando Francisco.

## Con nombre de distribuidor

| Fecha | Distribuidor | Nro | Total | Archivo |
|---|---|---|---|---|
| 08/09/2026 | EL ALMACEN DEL CELIACO | 0098 00080434 | 380.430,09 | `2026-09-08_almacen-del-celiaco_NP-0098-00080434_p1.jpg` + `_p2.jpg` |
| 07/10/2026 | RAIZ (Enria Martin David) | FACTURA A 00001-00024034 | 205.104,46 | `2026-10-07_raiz_factura-A-00001-00024034.jpg` |
| 08/10/2026 | DARIDIET | Presupuesto 0001-00040313 | 603.828,00 | `2026-10-08_daridiet_presupuesto-0001-00040313.jpg` |
| 08/10/2026 | BENSOR | Orden Web 14764 | 401.316,00 (a mano: 396.637) | `2026-10-08_bensor_orden-web-14764.jpg` |
| 08/10/2026 | LA FAYETTE | sin nro | 214.710 | `2026-10-08_la-fayette_san-jorge.jpg` |
| 09/10/2026 | PLACER VEGANO (Betiana Paola Pizzino) | 21135 | 67.400 | `2026-10-09_placer-vegano_21135.jpg` |
| 09/10/2026 | ZUCCHI | FACTURA A 0008-00000589 | 444.567,89 | `2026-10-09_zucchi_factura-A-0008-00000589_p1.jpg` + `_p2.jpg` |
| 20/10/2026 | BUVAS (nota a mano de Tati) | sin nro | 49.800 | `2026-10-20_buvas_nota-tati.jpg` |

## Sin nombre de distribuidor: hay que preguntarle a Tati

Estos no se cargan hasta saber de quien son. Sin proveedor no hay `id_proveedor`, y sin eso
Dux no acepta la compra.

| Fecha | Nro | Total | Que trae | Archivo |
|---|---|---|---|---|
| 07/10/2026 | 5555-00027962 | 41.501,96 | Tostadas Amadda, coco rallado | `2026-10-07_SIN-NOMBRE_5555-00027962.jpg` |
| 07/10/2026 | 009810 (Taloffice) | 87.200 | bobinas, bolsas, rollo cocina | `2026-10-07_SIN-NOMBRE_009810_bolsas-y-bobinas.jpg` |
| 08/10/2026 | sin nro | 215.580,78 | codigos 6000/7000/8000, galletitas y barras | `2026-10-08_SIN-NOMBRE_lista-codigos-6000_san-jorge.jpg` |
| 08/10/2026 | 65384339 | 28.400 (?) | cookies, tostados | `2026-10-08_SIN-NOMBRE_65384339_cookies.jpg` |
| 09/10/2026 | 833065 | 22.000 | 4 budines | `2026-10-09_SIN-NOMBRE_833065_budines.jpg` |
| 13/10/2026 | 74588 | 444.xxx (cortado) | Integra, Blue Patna, Doña Magdalena, Wakas | `2026-10-13_SIN-NOMBRE_74588_san-jorge.jpg` |
| 15/10/2026 | 833072 | borroso | tartas | `2026-10-15_SIN-NOMBRE_833072_tartas.jpg` |

El 833065 y el 833072 son del mismo talonario, asi que son del mismo proveedor.

## Notas sueltas, no son boletas

Papeles escritos a mano sin precios de proveedor o sin detalle de que llego. No mueven
stock por si solos.

| Que dice | Archivo |
|---|---|
| naranja 2, secos 1, manzana 3, coco 1, scons 2, cookies choco 15, cacao 15, avellanas 17 | `2026-10-09_SIN-NOMBRE_nota-papel-madera.jpg` |
| TATI: 2 clasicas, 1 coco, 3 griegos = 28.300 + lunes 5/10 + viernes 2/10 = 81.700 | `2026-10_SIN-NOMBRE_nota-tati-clasicas-griegos.jpg` |
| TATI: 1 sopa, 3 uva, 2 palta = 26.000 Pagado | `2026-10_SIN-NOMBRE_nota-tati-sopa-uva-palta.jpg` |
| Cañeti: ciabatta, prepizza, frolitas, scones, pepas, mix semillas = 62.700 | `2026-10_SIN-NOMBRE_caneti_ciabatta-prepizza.jpg` |

## Correcciones a mano que cambian lo que entra

- **ZUCCHI 0008-00000589**: devolver y descontar Harina de Avena Dicomere 23.357, descontar
  Salsa Teriyaki 4.131,5, y hay devolucion de 8 kg de mani sin sal de la boleta anterior.
  **Esas tres lineas no entran al stock, o entran con menos cantidad.**
- **BENSOR 14764**: Pita Chips Curcuma tachada con "NO" -> no llego, no entra. Dos renglones
  de Pasta de Mani marcados "s/?" -> cantidad a confirmar.
- **El 74588 del 13/10** dice "POR FAVOR CONTROLE SU PEDIDO" y tiene tildes y numeros
  cambiados a mano (ej. "2-1" en las barras de chocolate y avellanas): manda lo escrito a
  mano, no lo impreso.
