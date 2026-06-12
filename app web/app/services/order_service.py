from app.core.db import get_platform_status
from app.repositories.order_repository import (
    build_order_review as repo_build_order_review,
)
from app.repositories.order_repository import list_order_modes as repo_list_order_modes


def list_order_modes() -> list[dict]:
    return repo_list_order_modes()


def build_order_review(mode: str, location: str, week: int, threshold: float) -> dict:
    context = repo_build_order_review(mode=mode, location=location, week=week, threshold=threshold)
    context["page_title"] = context["mode_label"]
    context["platform"] = get_platform_status()
    return context
