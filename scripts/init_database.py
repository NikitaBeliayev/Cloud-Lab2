from __future__ import annotations

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from sqlalchemy import text

from common.db import get_engine
from common.schemas import SCHEMA_CATALOG, SCHEMA_ORDERS, SCHEMA_RETURNS
from scripts.seed_faker import run_faker_seed


DDL_STATEMENTS = [
    f"""
    IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{SCHEMA_ORDERS}')
        EXEC(N'CREATE SCHEMA [{SCHEMA_ORDERS}]');
    """,
    f"""
    IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{SCHEMA_CATALOG}')
        EXEC(N'CREATE SCHEMA [{SCHEMA_CATALOG}]');
    """,
    f"""
    IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{SCHEMA_RETURNS}')
        EXEC(N'CREATE SCHEMA [{SCHEMA_RETURNS}]');
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_orders.orders', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_orders.orders (
        order_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_orders_order PRIMARY KEY,
        customer_id UNIQUEIDENTIFIER NOT NULL,
        status NVARCHAR(32) NOT NULL,
        currency CHAR(3) NOT NULL,
        total_amount DECIMAL(12, 2) NOT NULL,
        idempotency_key NVARCHAR(128) NULL,
        created_at DATETIMEOFFSET(7) NOT NULL,
        updated_at DATETIMEOFFSET(7) NOT NULL,
        version INT NOT NULL DEFAULT 1,
        CONSTRAINT UQ_orders_idempotency UNIQUE (idempotency_key)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_orders_customer' AND object_id = OBJECT_ID(N'MikitaBeliayev_orders.orders'))
    CREATE INDEX IX_orders_customer ON MikitaBeliayev_orders.orders (customer_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_orders.order_lines', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_orders.order_lines (
        order_line_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_order_lines PRIMARY KEY,
        order_id UNIQUEIDENTIFIER NOT NULL,
        ingredient_sku NVARCHAR(64) NOT NULL,
        quantity DECIMAL(10, 3) NOT NULL,
        unit_price_snapshot DECIMAL(12, 4) NOT NULL,
        line_total DECIMAL(12, 2) NOT NULL,
        CONSTRAINT FK_order_lines_orders FOREIGN KEY (order_id) REFERENCES MikitaBeliayev_orders.orders (order_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_order_lines_order' AND object_id = OBJECT_ID(N'MikitaBeliayev_orders.order_lines'))
    CREATE INDEX IX_order_lines_order ON MikitaBeliayev_orders.order_lines (order_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_orders.order_status_history', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_orders.order_status_history (
        id BIGINT IDENTITY(1, 1) NOT NULL CONSTRAINT PK_order_status_history PRIMARY KEY,
        order_id UNIQUEIDENTIFIER NOT NULL,
        from_status NVARCHAR(32) NULL,
        to_status NVARCHAR(32) NULL,
        changed_at DATETIMEOFFSET(7) NOT NULL,
        actor NVARCHAR(64) NULL,
        CONSTRAINT FK_order_status_history_orders FOREIGN KEY (order_id) REFERENCES MikitaBeliayev_orders.orders (order_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_order_status_history_order' AND object_id = OBJECT_ID(N'MikitaBeliayev_orders.order_status_history'))
    CREATE INDEX IX_order_status_history_order ON MikitaBeliayev_orders.order_status_history (order_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_orders.shipments', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_orders.shipments (
        shipment_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_shipments PRIMARY KEY,
        order_id UNIQUEIDENTIFIER NOT NULL,
        carrier NVARCHAR(128) NULL,
        tracking_number NVARCHAR(128) NULL,
        shipped_at DATETIMEOFFSET(7) NULL,
        delivered_at DATETIMEOFFSET(7) NULL,
        CONSTRAINT FK_shipments_orders FOREIGN KEY (order_id) REFERENCES MikitaBeliayev_orders.orders (order_id),
        CONSTRAINT UQ_shipments_order UNIQUE (order_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_shipments_tracking' AND object_id = OBJECT_ID(N'MikitaBeliayev_orders.shipments'))
    CREATE INDEX IX_shipments_tracking ON MikitaBeliayev_orders.shipments (tracking_number);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_catalog.categories', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_catalog.categories (
        category_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_categories PRIMARY KEY,
        parent_category_id UNIQUEIDENTIFIER NULL,
        name NVARCHAR(128) NOT NULL,
        CONSTRAINT FK_categories_parent FOREIGN KEY (parent_category_id) REFERENCES MikitaBeliayev_catalog.categories (category_id)
    );
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_catalog.ingredients', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_catalog.ingredients (
        ingredient_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ingredients PRIMARY KEY,
        sku NVARCHAR(64) NOT NULL,
        name NVARCHAR(256) NOT NULL,
        description NVARCHAR(MAX) NULL,
        unit NVARCHAR(16) NOT NULL,
        category_id UNIQUEIDENTIFIER NOT NULL,
        is_active BIT NOT NULL CONSTRAINT DF_ingredients_active DEFAULT (1),
        created_at DATETIMEOFFSET(7) NOT NULL,
        updated_at DATETIMEOFFSET(7) NOT NULL,
        CONSTRAINT UQ_ingredients_sku UNIQUE (sku),
        CONSTRAINT FK_ingredients_categories FOREIGN KEY (category_id) REFERENCES MikitaBeliayev_catalog.categories (category_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_ingredients_category' AND object_id = OBJECT_ID(N'MikitaBeliayev_catalog.ingredients'))
    CREATE INDEX IX_ingredients_category ON MikitaBeliayev_catalog.ingredients (category_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_catalog.ingredient_prices', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_catalog.ingredient_prices (
        price_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_ingredient_prices PRIMARY KEY,
        ingredient_id UNIQUEIDENTIFIER NOT NULL,
        amount DECIMAL(12, 4) NOT NULL,
        currency CHAR(3) NOT NULL,
        valid_from DATETIMEOFFSET(7) NOT NULL,
        valid_to DATETIMEOFFSET(7) NULL,
        CONSTRAINT FK_prices_ingredients FOREIGN KEY (ingredient_id) REFERENCES MikitaBeliayev_catalog.ingredients (ingredient_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_prices_ingredient' AND object_id = OBJECT_ID(N'MikitaBeliayev_catalog.ingredient_prices'))
    CREATE INDEX IX_prices_ingredient ON MikitaBeliayev_catalog.ingredient_prices (ingredient_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_catalog.inventory', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_catalog.inventory (
        inventory_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_inventory PRIMARY KEY,
        ingredient_id UNIQUEIDENTIFIER NOT NULL,
        warehouse_id UNIQUEIDENTIFIER NOT NULL,
        quantity_on_hand DECIMAL(12, 3) NOT NULL,
        quantity_reserved DECIMAL(12, 3) NOT NULL,
        CONSTRAINT FK_inventory_ingredients FOREIGN KEY (ingredient_id) REFERENCES MikitaBeliayev_catalog.ingredients (ingredient_id),
        CONSTRAINT UQ_inventory_sku_wh UNIQUE (ingredient_id, warehouse_id)
    );
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_catalog.reservations', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_catalog.reservations (
        reservation_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_reservations PRIMARY KEY,
        ingredient_id UNIQUEIDENTIFIER NOT NULL,
        warehouse_id UNIQUEIDENTIFIER NOT NULL,
        order_id UNIQUEIDENTIFIER NOT NULL,
        quantity DECIMAL(12, 3) NOT NULL,
        state NVARCHAR(16) NOT NULL,
        CONSTRAINT UQ_reservations_policy UNIQUE (order_id, ingredient_id, warehouse_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_reservations_ing_wh' AND object_id = OBJECT_ID(N'MikitaBeliayev_catalog.reservations'))
    CREATE INDEX IX_reservations_ing_wh ON MikitaBeliayev_catalog.reservations (ingredient_id, warehouse_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_returns.return_requests', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_returns.return_requests (
        return_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_return_requests PRIMARY KEY,
        order_id UNIQUEIDENTIFIER NOT NULL,
        order_line_id UNIQUEIDENTIFIER NOT NULL,
        customer_id UNIQUEIDENTIFIER NOT NULL,
        status NVARCHAR(32) NOT NULL,
        reason_code NVARCHAR(64) NULL,
        requested_quantity DECIMAL(10, 3) NOT NULL,
        idempotency_key NVARCHAR(128) NULL,
        created_at DATETIMEOFFSET(7) NOT NULL,
        updated_at DATETIMEOFFSET(7) NOT NULL,
        CONSTRAINT UQ_returns_idempotency UNIQUE (idempotency_key)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_returns_order' AND object_id = OBJECT_ID(N'MikitaBeliayev_returns.return_requests'))
    CREATE INDEX IX_returns_order ON MikitaBeliayev_returns.return_requests (order_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_returns.return_status_history', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_returns.return_status_history (
        id BIGINT IDENTITY(1, 1) NOT NULL CONSTRAINT PK_return_status_history PRIMARY KEY,
        return_id UNIQUEIDENTIFIER NOT NULL,
        from_status NVARCHAR(32) NULL,
        to_status NVARCHAR(32) NULL,
        changed_at DATETIMEOFFSET(7) NOT NULL,
        CONSTRAINT FK_return_status_return FOREIGN KEY (return_id) REFERENCES MikitaBeliayev_returns.return_requests (return_id)
    );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_return_status_return' AND object_id = OBJECT_ID(N'MikitaBeliayev_returns.return_status_history'))
    CREATE INDEX IX_return_status_return ON MikitaBeliayev_returns.return_status_history (return_id);
    """,
    """
    IF OBJECT_ID(N'MikitaBeliayev_returns.refunds', N'U') IS NULL
    CREATE TABLE MikitaBeliayev_returns.refunds (
        refund_id UNIQUEIDENTIFIER NOT NULL CONSTRAINT PK_refunds PRIMARY KEY,
        return_id UNIQUEIDENTIFIER NOT NULL,
        amount DECIMAL(12, 2) NOT NULL,
        currency CHAR(3) NOT NULL,
        external_ref NVARCHAR(128) NULL,
        status NVARCHAR(32) NOT NULL,
        processed_at DATETIMEOFFSET(7) NULL,
        CONSTRAINT FK_refunds_return FOREIGN KEY (return_id) REFERENCES MikitaBeliayev_returns.return_requests (return_id),
        CONSTRAINT UQ_refunds_return UNIQUE (return_id)
    );
    """,
]


def run() -> None:
    engine = get_engine()
    with engine.begin() as conn:
        for stmt in DDL_STATEMENTS:
            conn.execute(text(stmt))
    run_faker_seed(engine)
    print("Database schemas/tables ensured and Faker bulk seed applied.")


if __name__ == "__main__":
    run()
