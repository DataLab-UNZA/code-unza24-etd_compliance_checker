"""Rule implementations. Importing this package registers every rule in REGISTRY."""

from . import abstract, frontmatter, language, lng, pag, prd, proposal, refs, sections, textread  # noqa: F401  (registration side effects)
from .base import REGISTRY, Context, Outcome, rule

__all__ = ["REGISTRY", "Context", "Outcome", "rule"]
