
## 2026-10-30 - C-013 (caja cerrada al 60-70%) no esta en el codigo
preparar-pedido.py usa el envase de la equivalencia. Si el proveedor vende suelto y en caja, la
equivalencia apunta al suelto (L-034) y nunca se propone la caja aunque falte el 70%. Falta: cuando
existe la caja del mismo producto, elegirla si cantidad >= 0.6 * tamano de caja.
