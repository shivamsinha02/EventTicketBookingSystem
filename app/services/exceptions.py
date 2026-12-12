from sqlalchemy.exc import IntegrityError


class ServiceError(Exception):
    """Base class for expected domain and application service failures."""


class NotFoundError(ServiceError):
    """Requested resource does not exist."""


class ConflictError(ServiceError):
    """Requested operation conflicts with current resource state."""


class PermissionDeniedError(ServiceError):
    """The caller is not allowed to perform the requested operation."""


def violated_constraint(error: IntegrityError) -> str | None:
    diagnostic = getattr(error.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None)
