from __future__ import annotations


class AxiomSDKError(Exception):
    """Base SDK error."""


class CanonicalizationError(AxiomSDKError, ValueError):
    """Raised when a record cannot be canonicalized per AEF."""


class ClientError(AxiomSDKError):
    """Raised for remote client failures."""


class ResponseShapeError(ClientError):
    """Raised when a remote server returns an unsupported payload shape."""


class AnchoringError(AxiomSDKError, ValueError):
    """Raised when hash anchoring fails or is unavailable."""
