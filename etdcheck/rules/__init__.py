"""Rule implementations. Importing this package registers every rule in REGISTRY."""

from . import abstract, pag, prd  # noqa: F401  (registration side effects)
from .base import REGISTRY, Context, Outcome, rule

__all__ = ["REGISTRY", "Context", "Outcome", "rule"]
