"""Puertos de salida: contratos de persistencia para arqueo de caja.

Define las interfaces que los adaptadores de infraestructura deben
implementar para gestionar sesiones de caja y movimientos manuales.
"""

from __future__ import annotations

from datetime import date
from typing import Optional, Protocol, runtime_checkable

from backend_trade_manager.domain.models.cash_close import CashClose, CashCloseSummary
from backend_trade_manager.domain.models.cash_movement import CashMovement
from backend_trade_manager.domain.models.profit import DailyProfit, ProfitSummary


@runtime_checkable
class CashCloseRepository(Protocol):
    """Puerto de salida para persistencia de arqueos de caja.

    Examples:
        >>> class MockCashRepo:
        ...     def get_open(self) -> Optional[CashClose]: return None
        ...     def save(self, c: CashClose) -> CashClose: return c
        >>> isinstance(MockCashRepo(), CashCloseRepository)
        True
    """

    def get_open(self, lock: bool = False) -> Optional[CashClose]:
        """Retorna el arqueo abierto actualmente, o None si no hay ninguno.

        Solo puede haber un arqueo abierto al mismo tiempo.

        Args:
            lock: Si True, reserva el arqueo hasta el fin de la transacción
                en curso, de modo que una venta y un cierre concurrentes se
                serialicen (una venta nunca queda asociada a una caja que se
                cerró mientras se procesaba).

        Returns:
            CashClose con ``closed_at=None``, o None si no existe.
        """
        ...

    def save(self, cash_close: CashClose) -> CashClose:
        """Persiste (INSERT o UPDATE) el arqueo de caja.

        Args:
            cash_close: Entidad a persistir.

        Returns:
            CashClose con ``id`` asignado por la DB.
        """
        ...


@runtime_checkable
class CashMovementRepository(Protocol):
    """Puerto de salida para persistencia de movimientos manuales de caja.

    Examples:
        >>> class MockMovRepo:
        ...     def save(self, m: CashMovement) -> CashMovement: return m
        ...     def list_by_cash_close(self, cid: int) -> list[CashMovement]: return []
        >>> isinstance(MockMovRepo(), CashMovementRepository)
        True
    """

    def save(self, movement: CashMovement) -> CashMovement:
        """Persiste un movimiento manual de caja.

        Args:
            movement: Entidad CashMovement a insertar.

        Returns:
            CashMovement con ``id`` asignado por la DB.
        """
        ...

    def list_by_cash_close(self, cash_close_id: int) -> list[CashMovement]:
        """Lista todos los movimientos de un arqueo de caja.

        Args:
            cash_close_id: ID del arqueo de caja.

        Returns:
            Lista de CashMovement ordenada por ``created_at`` ascendente.
        """
        ...


@runtime_checkable
class CashReportRepository(Protocol):
    """Puerto de consulta para resúmenes y rentabilidad de sesiones de caja."""

    def get_summary(self, cash_close: CashClose) -> CashCloseSummary:
        """Calcula el resumen (totales por medio de pago y movimientos) de una sesión.

        Args:
            cash_close: Sesión de caja persistida.

        Returns:
            CashCloseSummary.
        """
        ...

    def list_summaries(self, start: date, end: date) -> list[CashCloseSummary]:
        """Resúmenes de las sesiones abiertas dentro del rango de fechas.

        Args:
            start: Fecha inicial (inclusiva).
            end: Fecha final (inclusiva).

        Returns:
            Resúmenes ordenados por apertura descendente.
        """
        ...

    def get_profit_data(self, cash_close_id: int) -> ProfitSummary:
        """Rentabilidad de la sesión según ``cost_at_sale`` y sus gastos.

        Args:
            cash_close_id: PK de la sesión.

        Returns:
            ProfitSummary con ventas, costo, gastos y cantidad de ventas.
        """
        ...


@runtime_checkable
class ProfitReportRepository(Protocol):
    """Puerto de consulta para la rentabilidad agrupada por día."""

    def list_daily_profit(self, start: date, end: date) -> list[DailyProfit]:
        """Rentabilidad por día calendario dentro del rango.

        Las ventas (no anuladas) se agrupan por la fecha de la venta y los
        gastos por la fecha del movimiento, sin importar a qué caja pertenecen.

        Args:
            start: Fecha inicial (inclusiva).
            end: Fecha final (inclusiva).

        Returns:
            Solo los días con ventas o gastos, en orden ascendente.
        """
        ...
