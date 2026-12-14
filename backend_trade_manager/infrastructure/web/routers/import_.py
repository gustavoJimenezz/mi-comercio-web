"""Router de importación masiva de precios.

Endpoints:
    POST /api/import/preview   — sube archivo, devuelve columnas + preview de filas
    POST /api/import           — ejecuta la importación con mapeo y margen opcionales
    GET  /api/import/status    — estado de la importación en curso
    POST /api/import/categories — alta masiva de categorías (sincrónica)
"""

from __future__ import annotations

import json
import logging
import tempfile
import threading
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from backend_trade_manager.application.use_cases.import_categories import (
    CategoryImportRow,
    ImportCategories,
)
from backend_trade_manager.application.use_cases.update_bulk_prices import (
    ImportResult,
    ImportRowError,
    UpdateBulkPrices,
)
from backend_trade_manager.infrastructure.importers.bulk_price_importer import (
    BulkPriceImporter,
    ImportSheet,
    is_blank_row,
)
from backend_trade_manager.infrastructure.persistence.mariadb_category_repository import MariaDbCategoryRepository
from backend_trade_manager.infrastructure.persistence.mariadb_product_repository import MariadbProductRepository
from backend_trade_manager.infrastructure.persistence.mariadb_stock_movement_repository import (
    MariadbStockMovementRepository,
)
from backend_trade_manager.infrastructure.web.dependencies import get_session, require_admin

router = APIRouter(prefix="/api/import", tags=["import"])
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Estado en memoria de la importación activa
# ---------------------------------------------------------------------------

# Tope de errores/advertencias detallados que se guardan en memoria.
_MAX_ISSUES = 500


@dataclass
class ImportStatus:
    """Estado de la importación en curso o de la última terminada."""

    state: Literal["idle", "running", "done", "error"] = "idle"
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    error_count: int = 0
    error_message: Optional[str] = None
    errors: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)


def _issues_to_dicts(issues: list[ImportRowError]) -> list[dict]:
    """Serializa errores/advertencias de fila, recortados a ``_MAX_ISSUES``.

    Args:
        issues: Errores o advertencias del parseo.

    Returns:
        Lista de ``{row_number, barcode, reason}``.
    """
    return [
        {"row_number": i.row_number, "barcode": i.barcode, "reason": i.reason}
        for i in issues[:_MAX_ISSUES]
    ]


_import_lock = threading.Lock()
_current_import = ImportStatus()

_PREVIEW_ROWS = 100


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _save_temp(content: bytes, suffix: str) -> Path:
    """Guarda bytes en un archivo temporal y retorna su Path."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="pos_import_") as tmp:
        tmp.write(content)
        return Path(tmp.name)


def _validate_extension(filename: str) -> str:
    """Valida que la extensión sea soportada y retorna el suffix en minúsculas."""
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx", ".xls"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato no soportado. Solo CSV, XLSX o XLS.",
        )
    return suffix


def _preview_payload(sheet: ImportSheet) -> dict:
    """Arma la respuesta de preview sin filas vacías ni columnas de relleno.

    Las columnas sin encabezado (``col_N``) que no tienen ningún dato se
    descartan: suelen ser celdas con formato arrastrado en la planilla.

    Args:
        sheet: Hoja cargada.

    Returns:
        ``{columns, preview, total_rows}``.
    """
    rows = [r for r in sheet.iter_rows() if not is_blank_row(r)]
    columns = [
        c for c in sheet.columns
        if not (c.startswith("col_") and not any((r.get(c) or "").strip() for r in rows))
    ]
    preview = [{c: r.get(c, "") for c in columns} for r in rows[:_PREVIEW_ROWS]]
    return {"columns": columns, "preview": preview, "total_rows": len(rows)}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/preview")
async def preview_file(
    file: UploadFile = File(...),
    _auth: dict = Depends(require_admin),
):
    """Carga un archivo y devuelve columnas + filas de preview (sin importar).

    Permite al frontend mostrar el mapeo de columnas antes de confirmar
    la importación.

    Returns:
        ``{columns, preview, total_rows}``
        - ``columns``: lista de nombres de columnas del archivo.
        - ``preview``: primeras N filas como lista de dicts.
        - ``total_rows``: total de filas de datos (sin encabezado ni filas vacías).

    Raises:
        HTTPException 400: Si el archivo tiene extensión no soportada.
    """
    filename = file.filename or "archivo"
    suffix = _validate_extension(filename)
    content = await file.read()
    tmp_path = _save_temp(content, suffix)

    try:
        return _preview_payload(BulkPriceImporter().load(tmp_path))
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def start_import(
    request: Request,
    file: UploadFile = File(...),
    column_mapping: str = Form("{}"),
    global_margin: Optional[str] = Form(None),
    auth: dict = Depends(require_admin),
):
    """Inicia la importación masiva de precios desde un CSV o Excel.

    El archivo se procesa en background. Consultá ``GET /api/import/status``
    para el progreso.

    Args (form-data):
        file: Archivo CSV, XLSX o XLS.
        column_mapping: JSON con el mapeo ``{campo_destino: columna_archivo}``.
            Campos destino: ``barcode``, ``name``, ``net_cost``, ``sale_price``,
            ``category``, ``stock``, ``min_stock``, ``unit``, ``label``.
            Si no se envía, se usa el nombre de columna del archivo tal cual.
        global_margin: Margen porcentual para las filas sin ``sale_price``
            válido. Si no se envía, se usa el margen de cada fila o el default (30%).

    Returns:
        HTTP 202 Accepted si la importación se inició correctamente.

    Raises:
        HTTPException 409: Si ya hay una importación en curso.
        HTTPException 400: Si el archivo o el mapping tienen formato inválido.
    """
    global _current_import

    filename = file.filename or "archivo"
    suffix = _validate_extension(filename)

    with _import_lock:
        if _current_import.state == "running":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya hay una importación en curso. Esperá que termine.",
            )
        _current_import = ImportStatus(state="running")

    # Parsear column_mapping
    try:
        mapping: dict[str, str] = json.loads(column_mapping) if column_mapping else {}
    except json.JSONDecodeError as exc:
        with _import_lock:
            _current_import = ImportStatus(state="idle")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"column_mapping no es JSON válido: {exc}",
        ) from exc

    # Parsear global_margin
    parsed_margin: Optional[Decimal] = None
    if global_margin is not None and global_margin.strip():
        try:
            parsed_margin = Decimal(global_margin.strip())
        except InvalidOperation as exc:
            with _import_lock:
                _current_import = ImportStatus(state="idle")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"global_margin inválido: '{global_margin}'",
            ) from exc

    content = await file.read()
    # El thread usa su propia sesión: la del request se cierra al responder.
    session_factory = request.app.state.session_factory
    user_id: int = auth["user_id"]

    def _run_import() -> None:
        global _current_import
        tmp_path: Optional[Path] = None
        try:
            tmp_path = _save_temp(content, suffix)
            importer = BulkPriceImporter()
            sheet = importer.load(tmp_path)
            parse_result = importer.parse_dataframe(
                sheet,
                column_mapping=mapping or None,
                global_margin=parsed_margin,
            )

            if not parse_result.valid_rows:
                with _import_lock:
                    _current_import = ImportStatus(
                        state="done",
                        error_count=len(parse_result.errors),
                        error_message="No se encontraron filas válidas en el archivo.",
                        errors=_issues_to_dicts(parse_result.errors),
                        warnings=_issues_to_dicts(parse_result.warnings),
                    )
                return

            with session_factory() as session:
                try:
                    use_case = UpdateBulkPrices(
                        MariadbProductRepository(session),
                        MariadbStockMovementRepository(session),
                        MariaDbCategoryRepository(session),
                    )
                    result: ImportResult = use_case.execute(
                        parse_result.valid_rows, user_id=user_id
                    )
                    session.commit()
                except Exception:
                    session.rollback()
                    raise

            with _import_lock:
                _current_import = ImportStatus(
                    state="done",
                    inserted=result.inserted,
                    updated=result.updated,
                    skipped=result.skipped,
                    error_count=len(parse_result.errors),
                    errors=_issues_to_dicts(parse_result.errors),
                    warnings=_issues_to_dicts(parse_result.warnings),
                )

        except Exception as exc:
            logger.exception("Error durante la importación masiva")
            with _import_lock:
                _current_import = ImportStatus(state="error", error_message=str(exc))
        finally:
            if tmp_path and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    threading.Thread(target=_run_import, daemon=True).start()
    return {"detail": "Importación iniciada.", "filename": filename}


@router.get("/status")
def get_import_status(_auth: dict = Depends(require_admin)):
    """Retorna el estado de la importación en curso o la última completada.

    Returns:
        ``{state, inserted, updated, skipped, error_count, error_message,
        errors, warnings}``. ``errors`` y ``warnings`` son listas de
        ``{row_number, barcode, reason}`` (máximo ``_MAX_ISSUES`` cada una).
    """
    with _import_lock:
        return {
            "state": _current_import.state,
            "inserted": _current_import.inserted,
            "updated": _current_import.updated,
            "skipped": _current_import.skipped,
            "error_count": _current_import.error_count,
            "error_message": _current_import.error_message,
            "errors": list(_current_import.errors),
            "warnings": list(_current_import.warnings),
        }


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------

# Encabezados que identifican la columna de categorías (sin acentos ni mayúsculas).
_CATEGORY_HEADERS = ("categoria", "categorias", "departamento", "rubro", "nombre")


def _normalize_header(header: str) -> str:
    """Encabezado sin acentos, sin mayúsculas y sin espacios de los extremos."""
    decomposed = unicodedata.normalize("NFKD", header.strip())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _category_column(sheet: ImportSheet) -> str:
    """Elige la columna con los nombres de categoría.

    Busca un encabezado conocido (en el orden de ``_CATEGORY_HEADERS``); si no
    hay ninguno, usa la primera columna.

    Args:
        sheet: Hoja cargada.

    Returns:
        Nombre de la columna elegida.

    Raises:
        ValueError: Si la hoja no tiene columnas.
    """
    if not sheet.columns:
        raise ValueError("El archivo está vacío.")
    by_header = {_normalize_header(c): c for c in sheet.columns}
    for candidate in _CATEGORY_HEADERS:
        if candidate in by_header:
            return by_header[candidate]
    return sheet.columns[0]


@router.post("/categories")
def import_categories(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    _auth: dict = Depends(require_admin),
):
    """Crea o reactiva categorías desde un CSV o Excel, en una sola transacción.

    La fila 1 es el encabezado. Se lee la columna «Categoría» (también
    «Departamento», «Rubro» o «Nombre»); si no hay ninguna, la primera.

    Returns:
        ``{column, created, reactivated, unchanged, skipped}``; ``skipped`` es
        una lista de ``{row_number, name, reason}``.

    Raises:
        HTTPException 400: Extensión no soportada, archivo ilegible o vacío,
            o un nombre rechazado por la base (no se importa nada).
    """
    suffix = _validate_extension(file.filename or "archivo")
    tmp_path = _save_temp(file.file.read(), suffix)
    try:
        sheet = BulkPriceImporter().load(tmp_path)
        column = _category_column(sheet)
        rows = [
            CategoryImportRow(row_number=index + 2, name=row.get(column) or "")
            for index, row in enumerate(sheet.iter_rows())
        ]
        if not any(r.name.strip() for r in rows):
            raise ValueError(f"La columna «{column}» no tiene categorías.")
        result = ImportCategories(MariaDbCategoryRepository(session)).execute(rows)
        session.commit()
    except (ValueError, FileNotFoundError, ImportError) as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    return {
        "column": column,
        "created": result.created,
        "reactivated": result.reactivated,
        "unchanged": result.unchanged,
        "skipped": [
            {"row_number": s.row_number, "name": s.name, "reason": s.reason}
            for s in result.skipped
        ],
    }
