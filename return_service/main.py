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
    title="ReturnService",
    version="0.1.0",
    description="Reads returns schema (DB Returns per architecture).",
)


class ReturnRequestRow(BaseModel):
    return_id: UUID
    order_id: UUID
    order_line_id: UUID
    customer_id: UUID
    status: str
    reason_code: str | None
    requested_quantity: float
    idempotency_key: str | None
    created_at: Any
    updated_at: Any


class RefundRow(BaseModel):
    refund_id: UUID
    return_id: UUID
    amount: float
    currency: str
    external_ref: str | None
    status: str
    processed_at: Any | None


class ReturnStatusHistoryRow(BaseModel):
    id: int
    return_id: UUID
    from_status: str | None
    to_status: str | None
    changed_at: Any


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "return"}


@app.get("/returns", response_model=list[ReturnRequestRow])
def list_returns(limit: int = Query(50, ge=1, le=200)) -> list[ReturnRequestRow]:
    eng = get_engine()
    q = text(
        """
        SELECT TOP (:lim)
            return_id, order_id, order_line_id, customer_id, status, reason_code,
            requested_quantity, idempotency_key, created_at, updated_at
        FROM MikitaBeliayev_returns.return_requests
        ORDER BY created_at DESC
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q, {"lim": limit}).mappings().all()
    return [ReturnRequestRow.model_validate(dict(r)) for r in rows]


@app.get("/returns/{return_id}", response_model=ReturnRequestRow)
def get_return(return_id: UUID) -> ReturnRequestRow:
    eng = get_engine()
    q = text(
        """
        SELECT
            return_id, order_id, order_line_id, customer_id, status, reason_code,
            requested_quantity, idempotency_key, created_at, updated_at
        FROM MikitaBeliayev_returns.return_requests
        WHERE return_id = :rid
        """
    )
    with eng.connect() as conn:
        row = conn.execute(q, {"rid": str(return_id)}).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Return not found")
    return ReturnRequestRow.model_validate(dict(row))


@app.get("/returns/{return_id}/refund", response_model=RefundRow | None)
def get_refund(return_id: UUID) -> RefundRow | None:
    eng = get_engine()
    q = text(
        """
        SELECT refund_id, return_id, amount, currency, external_ref, status, processed_at
        FROM MikitaBeliayev_returns.refunds
        WHERE return_id = :rid
        """
    )
    with eng.connect() as conn:
        row = conn.execute(q, {"rid": str(return_id)}).mappings().first()
    if not row:
        return None
    return RefundRow.model_validate(dict(row))


@app.get("/returns/{return_id}/history", response_model=list[ReturnStatusHistoryRow])
def list_return_history(return_id: UUID) -> list[ReturnStatusHistoryRow]:
    eng = get_engine()
    q = text(
        """
        SELECT id, return_id, from_status, to_status, changed_at
        FROM MikitaBeliayev_returns.return_status_history
        WHERE return_id = :rid
        ORDER BY id
        """
    )
    with eng.connect() as conn:
        rows = conn.execute(q, {"rid": str(return_id)}).mappings().all()
    return [ReturnStatusHistoryRow.model_validate(dict(r)) for r in rows]


def main() -> None:
    import uvicorn

    port = int(os.environ.get("RETURN_SERVICE_PORT", "8003"))
    uvicorn.run("return_service.main:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()
