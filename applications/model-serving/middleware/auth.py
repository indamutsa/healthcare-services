"""
API key authentication dependencies.
"""

from fastapi import HTTPException, Request, status
import hmac
from typing import Optional


class APIKeyAuthenticator:
    """
    FastAPI dependency that checks an API key header.

    With required=False (inference) an unset key leaves the endpoint open, which is
    meant for local development only; set MODEL_API_KEY everywhere else. With
    required=True (model reload) an unset key disables the endpoint instead.
    """

    def __init__(
        self,
        expected_key: Optional[str],
        header_name: str = "X-API-Key",
        required: bool = False,
    ):
        self.expected_key = expected_key
        self.header_name = header_name
        self.required = required

    async def __call__(self, request: Request) -> None:
        if not self.expected_key:
            if not self.required:
                return
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Endpoint disabled: no admin key is configured",
            )

        header_key = request.headers.get(self.header_name)
        if header_key and hmac.compare_digest(
            header_key.encode("utf-8"), self.expected_key.encode("utf-8")
        ):
            return

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "API-Key"},
        )
