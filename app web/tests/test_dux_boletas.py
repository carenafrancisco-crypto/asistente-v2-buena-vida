from app.services.dux_boletas import cruzar, mismo_proveedor

PEDIDO = {"id": 1, "sucursal": "san-jorge", "proveedor": "LOW CARB", "creado": "2026-12-03 09:00:00", "mandado": "2026-12-03 10:00:00", "items": [
    {"id": 11, "sku": "100", "cantidad": 4}, {"id": 12, "sku": "200", "cantidad": 2},
    {"id": 13, "sku": "300", "cantidad": 10}, {"id": 14, "sku": "", "cantidad": 1}]}


def compra(suc=1, fecha="2026-12-04", prov="LOW CARB PANIFICACIONES", items=(("100", 4),), anulada=False):
    return {"id_sucursal": suc, "fecha": fecha, "anulada": anulada, "proveedor": {"razon_social": prov},
            "nro_comprobante": "X", "montos": {"total": 1}, "items": [{"cod_item": c, "ctd": q} for c, q in items]}


def test_nombres():
    assert mismo_proveedor("LOW CARB", "LOW CARB PANIFICACIONES")
    assert mismo_proveedor("Scortechini Liliana", "SCORTECHINI, LILIANA")
    assert not mismo_proveedor("REAL", "ZUCCHI")
    assert not mismo_proveedor("REAL", "JUAN CRAVERO GRANOLA CEREAL CRACK")
    assert not mismo_proveedor("RAIZ", "MANDALA RAIZ")
    assert mismo_proveedor("PISTACHO", "PISTACHO DANIELA NOVERO")


def test_dos_boletas_se_suman_y_marca_faltantes():
    r = cruzar(PEDIDO, [compra(items=(("100", 4), ("300", 5))), compra(suc=4, fecha="2026-12-05", items=(("300", 3),))])
    assert len(r["boletas"]) == 2
    assert r["faltan"] == [12]
    assert r["menos"] == [{"id": 13, "vino": 8.0}]
    assert r["sin_codigo"] == [14]


def test_ignora_otra_sucursal_anuladas_viejas_y_otro_proveedor():
    r = cruzar(PEDIDO, [compra(suc=2), compra(anulada=True), compra(fecha="2026-12-02"), compra(fecha="2026-12-20"), compra(prov="PEPINO")])
    assert r["boletas"] == [] and r["faltan"] == []


def test_tolerancia_kilos():
    r = cruzar(PEDIDO, [compra(items=(("100", 3.7), ("200", 2), ("300", 10)))])
    assert r["faltan"] == [] and r["menos"] == []
