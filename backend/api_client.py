"""Client connecting the Flask frontend to the AWS Lambda + DynamoDB backend APIs."""

import json
import os
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

from backend.lambda_handler import lambda_handler


class BackendApiError(Exception):
    """Raised when the backend API returns an error status or cannot be reached."""

    def __init__(self, message, status_code=500, payload=None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


def get_backend_api_url():
    """Return the configured AWS API Gateway base URL if set."""
    return os.environ.get("BACKEND_API_URL", "").strip().rstrip("/")


def call_backend(method, path, payload=None, query_params=None):
    """Call either the remote AWS Lambda API Gateway URL or the local Lambda handler."""
    method = method.upper()
    query_params = {k: v for k, v in (query_params or {}).items() if v is not None and v != ""}
    base_url = get_backend_api_url()

    if base_url:
        query_str = f"?{urllib_parse.urlencode(query_params)}" if query_params else ""
        url = f"{base_url}{path}{query_str}"
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib_request.Request(url, data=data, headers=headers, method=method)

        try:
            with urllib_request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib_error.HTTPError as exc:
            raw = exc.read().decode("utf-8")
            try:
                err_payload = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                err_payload = {"error": raw or "Backend API error."}
            raise BackendApiError(
                err_payload.get("error", "Backend API request failed."),
                status_code=exc.code,
                payload=err_payload,
            ) from exc
        except urllib_error.URLError as exc:
            raise BackendApiError(
                "Unable to reach the AWS Lambda API endpoint. Check BACKEND_API_URL and network access.",
                status_code=503,
            ) from exc

    # Local / EC2 fallback: invoke the Lambda handler directly against DynamoDB
    event = {
        "httpMethod": method,
        "path": path,
        "queryStringParameters": query_params,
        "body": json.dumps(payload) if payload is not None else "",
    }
    result = lambda_handler(event, None)
    status_code = int(result.get("statusCode", 500))
    body_text = result.get("body", "{}")
    parsed = json.loads(body_text) if body_text else {}

    if status_code >= 400:
        raise BackendApiError(
            parsed.get("error", "Backend request failed."),
            status_code=status_code,
            payload=parsed,
        )
    return parsed
