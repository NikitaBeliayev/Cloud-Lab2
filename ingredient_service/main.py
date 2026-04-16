from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import text

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from common.db import get_engine

app = FastAPI(
    title="IngredientService",
    version="0.1.0",
    description="Reads catalog schema (DB Catalog per architecture).",
)


class CategoryRow(BaseModel):
    category_id: UUID
    parent_category_id: UUID | None
    name: str


class IngredientRow(BaseModel):
    ingredient_id: UUID
    sku: str
    name: str
    description: str | None
    unit: str
    category_id: UUID
    is_active: bool
    created_at: Any
    updated_at: Any


class PriceRow(BaseModel):
    price_id: UUID
    ingredient_id: UUID
    amount: float
    currency: str
    valid_from: Any
    valid_to: Any | None


class InventoryRow(BaseModel):
    inventory_id: UUID
    ingredient_id: UUID
    warehouse_id: UUID
    quantity_on_hand: float
    quantity_reserved: float


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ingredient"}


@app.get("/categories", response_model=list[CategoryRow])
def list_categories() -> list[CategoryRow]:
    eng = get_engine()
    q = text(
        """
        SELECT category_id, parent_category_id, name
        FROM MikitaBeliayev_catalog.categories
        ORDER BY name
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q).mappings().all()
    return [CategoryRow.model_validate(dict(r)) for r in rows]


@app.get("/ingredients", response_model=list[IngredientRow])
def list_ingredients(
    limit: int = Query(100, ge=1, le=500), active_only: bool = Query(True)
) -> list[IngredientRow]:
    eng = get_engine()
    if active_only:
        q = text(
            """
            SELECT TOP (:lim)
                ingredient_id, sku, name, description, unit, category_id, is_active, created_at, updated_at
            FROM MikitaBeliayev_catalog.ingredients
            WHERE is_active = 1
            ORDER BY name
            """
        )
    else:
        q = text(
            """
            SELECT TOP (:lim)
                ingredient_id, sku, name, description, unit, category_id, is_active, created_at, updated_at
            FROM MikitaBeliayev_catalog.ingredients
            ORDER BY name
            """
        )
    with eng.connect() as conn:
        rows = conn.execute(q, {"lim": limit}).mappings().all()
    out: list[IngredientRow] = []
    for r in rows:
        d = dict(r)
        d["is_active"] = bool(d.get("is_active"))
        out.append(IngredientRow.model_validate(d))
    return out


@app.get("/ingredients/{ingredient_id}", response_model=IngredientRow)
def get_ingredient(ingredient_id: UUID) -> IngredientRow:
    eng = get_engine()
    q = text(
        """
        SELECT ingredient_id, sku, name, description, unit, category_id, is_active, created_at, updated_at
        FROM MikitaBeliayev_catalog.ingredients
        WHERE ingredient_id = :iid
        """
    )
    with eng.connect() as conn:
        row = conn.execute(q, {"iid": str(ingredient_id)}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    d = dict(row)
    d["is_active"] = bool(d.get("is_active"))
    return IngredientRow.model_validate(d)


@app.get("/ingredients/{ingredient_id}/prices", response_model=list[PriceRow])
def list_prices(ingredient_id: UUID) -> list[PriceRow]:
    eng = get_engine()
    q = text(
        """
        SELECT price_id, ingredient_id, amount, currency, valid_from, valid_to
        FROM MikitaBeliayev_catalog.ingredient_prices
        WHERE ingredient_id = :iid
        ORDER BY valid_from DESC
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q, {"iid": str(ingredient_id)}).mappings().all()
    return [PriceRow.model_validate(dict(r)) for r in rows]


@app.get("/inventory", response_model=list[InventoryRow])
def list_inventory(limit: int = Query(100, ge=1, le=500)) -> list[InventoryRow]:
    eng = get_engine()
    q = text(
        """
        SELECT TOP (:lim)
            inventory_id, ingredient_id, warehouse_id, quantity_on_hand, quantity_reserved
        FROM MikitaBeliayev_catalog.inventory
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q, {"lim": limit}).mappings().all()
    return [InventoryRow.model_validate(dict(r)) for r in rows]


def main() -> None:
    import uvicorn

    port = int(os.environ.get("INGREDIENT_SERVICE_PORT", "8002"))
    uvicorn.run("ingredient_service.main:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
