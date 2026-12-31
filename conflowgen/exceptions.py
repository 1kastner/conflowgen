"""
Shared exception classes that are raised in multiple locations throughout the codebase.

Exceptions that are specific to a single module should remain defined in that module.
This file is for exceptions that can occur in multiple places and need to be imported
from a common location.
"""


class ContainerLengthMissingException(Exception):
    """Raised when a container length is missing from a distribution."""
