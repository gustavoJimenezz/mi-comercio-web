"""Re-exporta los puertos de catálogo para compatibilidad."""

from backend.domain.ports.product_repository import ProductRepository, VariantRepository, VariantView

__all__ = ["ProductRepository", "VariantRepository", "VariantView"]
