"""Re-exporta los puertos de catálogo para compatibilidad."""

from domain.ports.product_repository import ProductRepository, VariantRepository, VariantView

__all__ = ["ProductRepository", "VariantRepository", "VariantView"]
