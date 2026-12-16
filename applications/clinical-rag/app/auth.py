"""Bearer authentication and conversation-thread scoping for the HTTP API.

Pure standard-library helpers so they can be tested without the service stack.
"""
import hashlib
import hmac
import re

_USER_PATTERN = re.compile(r"^[A-Za-z0-9._@:-]{1,128}$")


class AuthenticationError(Exception):
    """The request carries no valid bearer token."""


class InvalidUserError(ValueError):
    """The X-User header is not an acceptable principal label."""


def bearer_token(authorization: str | None) -> str | None:
    """Return the token from a single `Authorization: Bearer <token>` value."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def authenticate(authorization: str | None, expected_token: str | None) -> str:
    """Return the presented token when it matches the configured one, else raise."""
    if not expected_token:
        raise AuthenticationError("No API token is configured.")
    presented = bearer_token(authorization)
    if presented is None or not hmac.compare_digest(presented.encode(), expected_token.encode()):
        raise AuthenticationError("Valid bearer authentication is required.")
    return presented


def principal_id(token: str, user: str | None = None) -> str:
    """Derive a stable, non-reversible principal from the validated token and optional X-User label.

    The user label only narrows the principal after the token has been validated, so a caller
    cannot claim another token holder's conversations by changing the label alone.
    """
    label = (user or "").strip()
    if label and not _USER_PATTERN.fullmatch(label):
        raise InvalidUserError("X-User must be 1-128 characters from A-Z, a-z, 0-9, and . _ @ : -")
    return hmac.new(token.encode(), f"principal:{label}".encode(), hashlib.sha256).hexdigest()[:32]


def scoped_thread_key(principal: str, thread_id: str) -> str:
    """Checkpoint key for a client-chosen thread, private to one principal."""
    return f"{principal}:{thread_id}"
