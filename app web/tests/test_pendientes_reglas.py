import pytest

from app.services.pendientes_reglas import clasificar


CASOS = [
    ("falta avena", "faltantes", "san-jorge", "avena"),
    ("faltan almendras", "faltantes", "san-jorge", "almendras"),
    ("Faltan Almendras", "faltantes", "san-jorge", "almendras"),
    ("se acabó la yerba", "faltantes", "san-jorge", "yerba"),
    ("se termino el aceite de coco", "faltantes", "san-jorge", "aceite de coco"),
    ("no queda miel", "faltantes", "san-jorge", "miel"),
    ("no hay pasas de uva", "faltantes", "san-jorge", "pasas de uva"),
    ("quedan pocas almendras", "faltantes", "san-jorge", "almendras"),
    ("necesitamos stevia", "faltantes", "san-jorge", "stevia"),
    ("que falta avena", "faltantes", "san-jorge", "avena"),
    ("hay que comprar bolsas", "compras", "san-jorge", "bolsas"),
    ("anota para comprar detergente", "compras", "san-jorge", "detergente"),
    ("comprar papel de cocina", "compras", "san-jorge", "papel de cocina"),
    ("falta comprar leche", "compras", "san-jorge", "leche"),
    ("hay que pagar la luz", "pagos", "san-jorge", "la luz"),
    ("pagarle al de las semillas", "pagos", "san-jorge", "al de las semillas"),
    ("vence el alquiler el 10", "pagos", "san-jorge", "vence el alquiler el 10"),
    ("falta pagar la luz", "pagos", "san-jorge", "la luz"),
    ("acordate de llamar al contador", "tareas", "san-jorge", "llamar al contador"),
    ("limpiar la heladera", "tareas", "san-jorge", "limpiar la heladera"),
    ("hay que ordenar el deposito", "tareas", "san-jorge", "ordenar el deposito"),
    ("para el trebol que falta avena", "faltantes", "el-trebol", "avena"),
    ("en el Trébol no queda miel", "faltantes", "el-trebol", "miel"),
    ("falta avena para el trebol", "faltantes", "el-trebol", "avena"),
    ("trebol hay que pagar el gas", "pagos", "el-trebol", "el gas"),
    ("falta", "tareas", "san-jorge", "falta"),
    ("anota", "tareas", "san-jorge", "anota"),
    ("para san jorge falta avena", "faltantes", "san-jorge", "avena"),
    ("en San Jorge no queda miel", "faltantes", "san-jorge", "miel"),
    ("san jorge poroto aduki", "tareas", "san-jorge", "poroto aduki"),
]


@pytest.mark.parametrize("frase,lista,sucursal,texto", CASOS)
def test_clasificar(frase, lista, sucursal, texto):
    assert clasificar(frase) == {"texto": texto, "lista": lista, "sucursal": sucursal}


def test_solo_signos_no_queda_vacio():
    assert clasificar("!!!") == {"texto": "!!!", "lista": "tareas", "sucursal": "san-jorge"}
