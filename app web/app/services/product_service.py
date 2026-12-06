from app.repositories.product_repository import (
    get_product_editor as repo_get_product_editor,
    list_incomplete_products as repo_list_incomplete_products,
)
from app.repositories.product_repository import list_products as repo_list_products
from app.repositories.product_repository import list_supplier_options as repo_list_supplier_options
from app.repositories.product_repository import save_product_editor as repo_save_product_editor


def list_products() -> list[dict]:
    return repo_list_products()


def list_incomplete_products(location: str = "san-jorge") -> list[dict]:
    return repo_list_incomplete_products(location)


def list_supplier_options() -> list[str]:
    return repo_list_supplier_options()


def get_product_editor(sku: str) -> dict | None:
    return repo_get_product_editor(sku)


def save_product_editor(
    sku: str,
    supplier_main: str,
    supplier_secondary: str,
    ideal_san_jorge: float,
    ideal_el_trebol: float,
) -> None:
    repo_save_product_editor(
        sku=sku,
        supplier_main=supplier_main,
        supplier_secondary=supplier_secondary,
        ideal_san_jorge=ideal_san_jorge,
        ideal_el_trebol=ideal_el_trebol,
    )
