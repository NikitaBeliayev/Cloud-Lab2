from __future__ import annotations

import os

import pyodbc


def resolve_odbc_driver() -> str:
    if name := os.environ.get("ODBC_DRIVER"):
        return name
    drivers = set(pyodbc.drivers())
    for candidate in (
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "ODBC Driver 13 for SQL Server",
        "SQL Server Native Client 11.0",
        "SQL Server",
    ):
        if candidate in drivers:
            return candidate
    raise RuntimeError(
        "No SQL Server ODBC driver found. Install "
        "'Microsoft ODBC Driver 18 for SQL Server' or set ODBC_DRIVER in the environment. "
        f"Installed drivers: {sorted(drivers)}"
    )
