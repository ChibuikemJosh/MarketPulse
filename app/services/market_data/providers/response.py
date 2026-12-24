"""Safe decoding helpers for external market-data provider responses."""

from collections.abc import Mapping

from app.services.market_data.models import ProviderFailure


def decode_provider_response(response, provider: str, operation: str) -> dict | ProviderFailure:
    """Decode a JSON object and normalize HTTP- and payload-level errors."""
    status_code = getattr(response, "status_code", 200)
    if status_code >= 400:
        return ProviderFailure(
            provider,
            operation,
            f"HTTP request failed with status {status_code}",
            retryable=status_code == 429 or status_code >= 500,
            status_code=status_code,
        )

    try:
        payload = response.json()
    except (TypeError, ValueError):
        return ProviderFailure(provider, operation, "Provider returned invalid JSON", retryable=False)

    if not isinstance(payload, Mapping):
        return ProviderFailure(provider, operation, "Provider returned an invalid response", retryable=False)

    payload_status = str(payload.get("status", "")).lower()
    payload_code = payload.get("code")
    try:
        payload_code = int(payload_code) if payload_code is not None else None
    except (TypeError, ValueError):
        payload_code = None

    failed = payload_status == "error" or payload.get("success") is False or (
        payload_code is not None and payload_code >= 400
    )
    if failed:
        code = payload_code if payload_code and payload_code >= 400 else None
        message = payload.get("message") or payload.get("error") or "Provider reported an error"
        return ProviderFailure(
            provider,
            operation,
            str(message),
            retryable=code == 429 or (code is not None and code >= 500),
            status_code=code,
        )
    return dict(payload)
