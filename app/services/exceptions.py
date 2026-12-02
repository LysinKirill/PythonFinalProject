"""Domain exceptions raised by services and translated to HTTP errors by routers."""


class NotFoundError(Exception):
    """The requested entity does not exist."""


class PermissionDeniedError(Exception):
    """The user is not allowed to perform the operation."""


class AlreadyMemberError(Exception):
    """The user is already a member of the board."""


class MemberNotFoundError(Exception):
    """The user to be removed is not a member of the board."""


class InvalidOperationError(Exception):
    """The operation violates a business rule."""
