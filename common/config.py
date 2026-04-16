from __future__ import annotations

import os
import urllib.parse
from pathlib import Path

from dotenv import load_dotenv

from .odbc_driver import resolve_odbc_driver


def _load_env() -> None:
    here = Path(__file__).resolve()
    for parent in [here.parent] + list(here.parents):
        env_path = parent / "env"
        if env_path.is_file():
            load_dotenv(env_path)
            return
    load_dotenv()


_load_env()


def get_sqlalchemy_url() -> str:
    user = os.environ["DB_USERNAME"]
    password = os.environ["DB_PASSWORD"]
    server = os.environ["DB_SERVER"].removeprefix("tcp:")
    if "," not in server and ":1433" not in server:
        server = f"{server},1433"
    database = os.environ["DB_DATABASE"]

    driver = resolve_odbc_driver()
    odbc = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"UID={user};"
        f"PWD={password};"
        "Encrypt=yes;"
        "TrustServerCertificate=no;"
    )
    quoted = urllib.parse.quote_plus(odbc)
    return f"mssql+pyodbc:///?odbc_connect={quoted}"
