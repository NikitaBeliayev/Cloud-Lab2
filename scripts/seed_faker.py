from __future__ import annotations

import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from faker import Faker
from sqlalchemy import text
from sqlalchemy.engine import Engine

from common.schemas import SCHEMA_CATALOG, SCHEMA_ORDERS, SCHEMA_RETURNS

MIN_ROWS = 1000

ORDER_STATUSES = [
    "Draft",
    "Submitted",
    "Paid",
    "Confirmed",
    "Packing",
    "Shipped",
    "Delivered",
    "Cancelled",
]
RETURN_STATUSES = [
    "Requested",
    "Approved",
    "Rejected",
    "InTransit",
    "Received",
    "Refunded",
    "Closed",
]
RESERVATION_STATES = ["active", "committed", "released"]
REFUND_STATUSES = ["Pending", "Completed", "Failed", "Processing"]
CURRENCIES = ["USD", "EUR", "GBP"]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


DELETE_STMTS = [
    f"DELETE FROM [{SCHEMA_RETURNS}].refunds",
    f"DELETE FROM [{SCHEMA_RETURNS}].return_status_history",
    f"DELETE FROM [{SCHEMA_RETURNS}].return_requests",
    f"DELETE FROM [{SCHEMA_CATALOG}].reservations",
    f"DELETE FROM [{SCHEMA_ORDERS}].shipments",
    f"DELETE FROM [{SCHEMA_ORDERS}].order_status_history",
    f"DELETE FROM [{SCHEMA_ORDERS}].order_lines",
    f"DELETE FROM [{SCHEMA_ORDERS}].orders",
    f"DELETE FROM [{SCHEMA_CATALOG}].inventory",
    f"DELETE FROM [{SCHEMA_CATALOG}].ingredient_prices",
    f"DELETE FROM [{SCHEMA_CATALOG}].ingredients",
    f"DELETE FROM [{SCHEMA_CATALOG}].categories",
]


def _run_deletes_and_inserts(engine: Engine, insert_batches: list[tuple[str, list[tuple[Any, ...]]]]) -> None:
    raw = engine.raw_connection()
    try:
        raw.autocommit = False
        cur = raw.cursor()
        for sql in DELETE_STMTS:
            cur.execute(sql)
        cur.fast_executemany = True
        for sql, rows in insert_batches:
            if rows:
                cur.executemany(sql, rows)
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def run_faker_seed(engine: Engine, min_rows: int = MIN_ROWS) -> None:
    fake = Faker()
    Faker.seed(424242)
    random.seed(424242)

    cat = SCHEMA_CATALOG
    ord_ = SCHEMA_ORDERS
    ret = SCHEMA_RETURNS

    category_ids = [uuid.uuid4() for _ in range(min_rows)]
    root_ids = category_ids[:150]
    parent_for = [None] * 150 + [random.choice(root_ids) for _ in range(min_rows - 150)]

    ingredient_ids = [uuid.uuid4() for _ in range(min_rows)]
    skus = [f"SK-{i:07d}" for i in range(min_rows)]
    warehouse_ids = [uuid.uuid4() for _ in range(25)]

    price_ids = [uuid.uuid4() for _ in range(min_rows)]
    inventory_ids = [uuid.uuid4() for _ in range(min_rows)]

    order_ids = [uuid.uuid4() for _ in range(min_rows)]
    customer_ids = [uuid.uuid4() for _ in range(min_rows)]

    ing_rows: list[tuple] = []
    price_rows: list[tuple] = []
    inv_rows: list[tuple] = []
    sku_price: dict[str, Decimal] = {}

    for i in range(min_rows):
        cid = random.choice(category_ids)
        sku = skus[i]
        unit = random.choice(["g", "kg", "l", "ml", "pcs"])
        name = fake.catch_phrase()[:250]
        desc = fake.text(max_nb_chars=400) if random.random() > 0.1 else None
        now = _utcnow()
        ing_rows.append(
            (
                ingredient_ids[i],
                sku,
                name,
                desc,
                unit,
                cid,
                1 if random.random() > 0.05 else 0,
                now,
                now,
            )
        )
        amt = Decimal(str(round(random.uniform(0.5, 99.99), 4)))
        currency = random.choice(CURRENCIES)
        vf = now - timedelta(days=random.randint(1, 400))
        vt = None if random.random() > 0.15 else vf + timedelta(days=30)
        price_rows.append((price_ids[i], ingredient_ids[i], amt, currency, vf, vt))
        sku_price[sku] = amt

        wh = warehouse_ids[i % len(warehouse_ids)]
        inv_rows.append(
            (
                inventory_ids[i],
                ingredient_ids[i],
                wh,
                Decimal(str(round(random.uniform(0, 5000), 3))),
                Decimal(str(round(random.uniform(0, 200), 3))),
            )
        )

    cat_rows = []
    for i in range(min_rows):
        nm = (fake.word().capitalize() + " " + fake.word())[:128]
        cat_rows.append((category_ids[i], parent_for[i], nm))

    order_rows: list[tuple] = []
    line_rows: list[tuple] = []
    line_ids: list[uuid.UUID] = []
    order_totals: dict[uuid.UUID, Decimal] = {oid: Decimal("0") for oid in order_ids}

    for oi, oid in enumerate(order_ids):
        cust = customer_ids[oi]
        st = random.choice(ORDER_STATUSES)
        cur = random.choice(CURRENCIES)
        total = Decimal("0")
        idem = f"idem-{oid}"
        now = _utcnow()
        ver = random.randint(1, 5)
        order_rows.append((oid, cust, st, cur, total, idem, now, now, ver))

        for _ in range(2):
            lid = uuid.uuid4()
            line_ids.append(lid)
            sku = random.choice(skus)
            qty = Decimal(str(round(random.uniform(0.25, 20), 3)))
            unit_p = sku_price[sku]
            lt = (qty * unit_p).quantize(Decimal("0.01"))
            order_totals[oid] += lt
            line_rows.append((lid, oid, sku, qty, unit_p, lt))

    for i, oid in enumerate(order_ids):
        row = list(order_rows[i])
        row[4] = order_totals[oid]
        order_rows[i] = tuple(row)

    osh_rows: list[tuple] = []
    for oid in order_ids:
        prev = None
        for step in range(random.randint(2, 4)):
            to_st = random.choice(ORDER_STATUSES)
            changed = _utcnow() - timedelta(minutes=random.randint(1, 10000))
            actor = random.choice(["user", "system", "admin", "payment"])
            osh_rows.append((oid, prev, to_st, changed, actor))
            prev = to_st
    while len(osh_rows) < min_rows:
        oid = random.choice(order_ids)
        osh_rows.append(
            (
                oid,
                random.choice(ORDER_STATUSES),
                random.choice(ORDER_STATUSES),
                _utcnow() - timedelta(seconds=random.randint(1, 86400)),
                "system",
            )
        )

    ship_rows: list[tuple] = []
    for oid in order_ids:
        ship_rows.append(
            (
                uuid.uuid4(),
                oid,
                fake.company()[:120],
                fake.bothify(text="TRK-########??"),
                _utcnow() - timedelta(hours=random.randint(1, 200)),
                None if random.random() > 0.4 else _utcnow() - timedelta(hours=1),
            )
        )

    ing_wh: dict[uuid.UUID, uuid.UUID] = {
        ingredient_ids[i]: inv_rows[i][2] for i in range(min_rows)
    }

    res_rows: list[tuple] = []
    for i in range(min_rows):
        oid = order_ids[i]
        ing = ingredient_ids[i % min_rows]
        wh = ing_wh[ing]
        res_rows.append(
            (
                uuid.uuid4(),
                ing,
                wh,
                oid,
                Decimal(str(round(random.uniform(0.1, 50), 3))),
                random.choice(RESERVATION_STATES),
            )
        )

    line_to_order = {r[0]: r[1] for r in line_rows}
    order_to_customer = {r[0]: r[1] for r in order_rows}
    ret_ids = [uuid.uuid4() for _ in range(min_rows)]
    ret_req_rows: list[tuple] = []
    for i in range(min_rows):
        lid = line_ids[i]
        oid = line_to_order[lid]
        cust = order_to_customer[oid]
        ret_req_rows.append(
            (
                ret_ids[i],
                oid,
                lid,
                cust,
                random.choice(RETURN_STATUSES),
                fake.word()[:60],
                Decimal(str(round(random.uniform(0.1, 10), 3))),
                f"ret-idem-{ret_ids[i]}",
                _utcnow() - timedelta(days=random.randint(0, 90)),
                _utcnow(),
            )
        )

    rsh_rows: list[tuple] = []
    for rid in ret_ids:
        prev = None
        for _ in range(random.randint(1, 3)):
            to_s = random.choice(RETURN_STATUSES)
            rsh_rows.append(
                (rid, prev, to_s, _utcnow() - timedelta(hours=random.randint(1, 500)))
            )
            prev = to_s
    while len(rsh_rows) < min_rows:
        rid = random.choice(ret_ids)
        rsh_rows.append(
            (rid, random.choice(RETURN_STATUSES), random.choice(RETURN_STATUSES), _utcnow())
        )

    refund_rows: list[tuple] = []
    for i in range(min_rows):
        rid = ret_ids[i]
        amt = Decimal(str(round(random.uniform(1, 500), 2)))
        refund_rows.append(
            (
                uuid.uuid4(),
                rid,
                amt,
                random.choice(CURRENCIES),
                fake.bothify(text="pay_########")[:120],
                random.choice(REFUND_STATUSES),
                None if random.random() > 0.3 else _utcnow(),
            )
        )

    insert_batches: list[tuple[str, list[tuple[Any, ...]]]] = [
        (
            f"INSERT INTO [{cat}].categories (category_id, parent_category_id, name) VALUES (?, ?, ?)",
            [(r[0], r[1], r[2]) for r in cat_rows],
        ),
        (
            f"""INSERT INTO [{cat}].ingredients
            (ingredient_id, sku, name, description, unit, category_id, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ing_rows,
        ),
        (
            f"""INSERT INTO [{cat}].ingredient_prices
            (price_id, ingredient_id, amount, currency, valid_from, valid_to)
            VALUES (?, ?, ?, ?, ?, ?)""",
            price_rows,
        ),
        (
            f"""INSERT INTO [{cat}].inventory
            (inventory_id, ingredient_id, warehouse_id, quantity_on_hand, quantity_reserved)
            VALUES (?, ?, ?, ?, ?)""",
            inv_rows,
        ),
        (
            f"""INSERT INTO [{ord_}].orders
            (order_id, customer_id, status, currency, total_amount, idempotency_key, created_at, updated_at, version)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            order_rows,
        ),
        (
            f"""INSERT INTO [{ord_}].order_lines
            (order_line_id, order_id, ingredient_sku, quantity, unit_price_snapshot, line_total)
            VALUES (?, ?, ?, ?, ?, ?)""",
            line_rows,
        ),
        (
            f"""INSERT INTO [{ord_}].order_status_history
            (order_id, from_status, to_status, changed_at, actor)
            VALUES (?, ?, ?, ?, ?)""",
            osh_rows,
        ),
        (
            f"""INSERT INTO [{ord_}].shipments
            (shipment_id, order_id, carrier, tracking_number, shipped_at, delivered_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            ship_rows,
        ),
        (
            f"""INSERT INTO [{cat}].reservations
            (reservation_id, ingredient_id, warehouse_id, order_id, quantity, state)
            VALUES (?, ?, ?, ?, ?, ?)""",
            res_rows,
        ),
        (
            f"""INSERT INTO [{ret}].return_requests
            (return_id, order_id, order_line_id, customer_id, status, reason_code, requested_quantity,
             idempotency_key, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ret_req_rows,
        ),
        (
            f"""INSERT INTO [{ret}].return_status_history
            (return_id, from_status, to_status, changed_at)
            VALUES (?, ?, ?, ?)""",
            rsh_rows,
        ),
        (
            f"""INSERT INTO [{ret}].refunds
            (refund_id, return_id, amount, currency, external_ref, status, processed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            refund_rows,
        ),
    ]
    _run_deletes_and_inserts(engine, insert_batches)

    with engine.connect() as c:
        checks = [
            (f"[{cat}].categories", min_rows),
            (f"[{cat}].ingredients", min_rows),
            (f"[{cat}].ingredient_prices", min_rows),
            (f"[{cat}].inventory", min_rows),
            (f"[{ord_}].orders", min_rows),
            (f"[{ord_}].order_lines", len(line_rows)),
            (f"[{ord_}].order_status_history", len(osh_rows)),
            (f"[{ord_}].shipments", min_rows),
            (f"[{cat}].reservations", min_rows),
            (f"[{ret}].return_requests", min_rows),
            (f"[{ret}].return_status_history", len(rsh_rows)),
            (f"[{ret}].refunds", min_rows),
        ]
        for tbl, _ in checks:
            n = c.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar()
            if n < min_rows and "order_lines" not in tbl and "order_status" not in tbl and "return_status" not in tbl:
                raise RuntimeError(f"{tbl} count {n} < {min_rows}")
        print(
            "Faker seed OK:",
            f"categories={min_rows}, ingredients={min_rows}, orders={min_rows}, "
            f"order_lines={len(line_rows)}, history_osh={len(osh_rows)}, history_rsh={len(rsh_rows)}",
        )


if __name__ == "__main__":
    from common.db import get_engine

    run_faker_seed(get_engine())
