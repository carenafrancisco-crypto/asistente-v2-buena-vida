import threading
import time
from pathlib import Path

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials


SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
]

WRITE_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
]

# Cache anti-429: cada carga del pedido lee 3 hojas y Google limita lecturas
# por minuto. TTL corto: la Sheet la escribe la desktop, 60s de atraso no afecta.
CACHE_TTL_SECONDS = 60

_lock = threading.Lock()
_df_cache: dict[tuple[str, str], tuple[float, pd.DataFrame]] = {}
_client_cache: dict[str, gspread.Client] = {}


def _get_read_client(credentials_path: str | Path) -> gspread.Client:
    key = str(credentials_path)
    with _lock:
        client = _client_cache.get(key)
    if client is None:
        creds = Credentials.from_service_account_file(key, scopes=SCOPES)
        client = gspread.authorize(creds)
        with _lock:
            _client_cache[key] = client
    return client


def read_sheet_as_dataframe(
    spreadsheet_id: str,
    worksheet_name: str,
    credentials_path: str | Path,
) -> pd.DataFrame:
    cache_key = (spreadsheet_id, worksheet_name)
    now = time.monotonic()
    with _lock:
        cached = _df_cache.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return cached[1].copy()

    client = _get_read_client(credentials_path)
    spreadsheet = client.open_by_key(spreadsheet_id)
    worksheet = spreadsheet.worksheet(worksheet_name)
    data = worksheet.get_all_values()
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data[1:], columns=data[0])
    with _lock:
        _df_cache[cache_key] = (now, df)
    return df.copy()


def invalidate_sheet_cache() -> None:
    with _lock:
        _df_cache.clear()


def write_sheet_dataframe(
    spreadsheet_id: str,
    worksheet_name: str,
    credentials_path: str | Path,
    df: pd.DataFrame,
) -> None:
    """Port fiel de _escribir_hoja_drive de la desktop v4.17: update A1 primero
    y resize despues, para no dejar la hoja vacia si falla el update."""
    creds = Credentials.from_service_account_file(
        str(credentials_path),
        scopes=WRITE_SCOPES,
    )
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(spreadsheet_id)
    worksheet = spreadsheet.worksheet(worksheet_name)
    valores = [df.columns.tolist()] + df.fillna("").astype(str).values.tolist()
    filas = max(len(valores), 1)
    columnas = max(len(valores[0]) if valores else 0, 1)
    worksheet.update(values=valores, range_name="A1", value_input_option="RAW")
    worksheet.resize(rows=filas, cols=columnas)
    invalidate_sheet_cache()
