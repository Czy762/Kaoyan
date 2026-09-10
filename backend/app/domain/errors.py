"""Domain-level errors that persistence adapters can translate at their edges."""
from __future__ import annotations


class DomainError(Exception):
    """Base class for expected domain failures."""


class EntityNotFoundError(DomainError):
    """Raised when a requested domain entity cannot be found."""


class OwnershipError(DomainError):
    """Raised when an entity is accessed by an owner other than its owner."""


class ConflictError(DomainError):
    """Raised when an operation conflicts with the current domain state."""
