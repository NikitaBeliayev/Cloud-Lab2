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

app = FastAPI(title="OrderService", version="0.1.0", description="Reads orders schema (DB Orders per architecture).")


class OrderRow(BaseModel):
    order_id: UUID
    customer_id: UUID
    status: str
    currency: str
    total_amount: float
    idempotency_key: str | None
    created_at: Any
    updated_at: Any
    version: int


class OrderLineRow(BaseModel):
    order_line_id: UUID
    order_id: UUID
    ingredient_sku: str
    quantity: float
    unit_price_snapshot: float
    line_total: float


class ShipmentRow(BaseModel):
    shipment_id: UUID
    order_id: UUID
    carrier: str | None
    tracking_number: str | None
    shipped_at: Any | None
    delivered_at: Any | None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "order"}


@app.get("/orders", response_model=list[OrderRow])
def list_orders(limit: int = Query(50, ge=1, le=200)) -> list[OrderRow]:
    eng = get_engine()
    q = text(
        """
        SELECT TOP (:lim)
            order_id, customer_id, status, currency, total_amount,
            idempotency_key, created_at, updated_at, version
        FROM MikitaBeliayev_orders.orders
        ORDER BY created_at DESC
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q, {"lim": limit}).mappings().all()
    return [OrderRow.model_validate(dict(r)) for r in rows]


@app.get("/orders/{order_id}", response_model=OrderRow)
def get_order(order_id: UUID) -> OrderRow:
    eng = get_engine()
    q = text(
        """
        SELECT
            order_id, customer_id, status, currency, total_amount,
            idempotency_key, created_at, updated_at, version
        FROM MikitaBeliayev_orders.orders
        WHERE order_id = :oid
        """
    )
    with eng.connect() as conn:
        row = conn.execute(q, {"oid": str(order_id)}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Order not found")
    return OrderRow.model_validate(dict(row))


@app.get("/orders/{order_id}/lines", response_model=list[OrderLineRow])
def list_order_lines(order_id: UUID) -> list[OrderLineRow]:
    eng = get_engine()
    q = text(
        """
        SELECT order_line_id, order_id, ingredient_sku, quantity, unit_price_snapshot, line_total
        FROM MikitaBeliayev_orders.order_lines
        WHERE order_id = :oid
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q, {"oid": str(order_id)}).mappings().all()
    return [OrderLineRow.model_validate(dict(r)) for r in rows]


@app.get("/orders/{order_id}/shipment", response_model=ShipmentRow | None)
def get_shipment(order_id: UUID) -> ShipmentRow | None:
    eng = get_engine()
    q = text(
        """
        SELECT shipment_id, order_id, carrier, tracking_number, shipped_at, delivered_at
        FROM MikitaBeliayev_orders.shipments
        WHERE order_id = :oid
        """
    )
    with eng.connect() as conn:
        row = conn.execute(q, {"oid": str(order_id)}).mappings().first()
    if not row:
        return None
    return ShipmentRow.model_validate(dict(row))


def main() -> None:
    import uvicorn

    port = int(os.environ.get("ORDER_SERVICE_PORT", "8001"))
    uvicorn.run("order_service.main:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
