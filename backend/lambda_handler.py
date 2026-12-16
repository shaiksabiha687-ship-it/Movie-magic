"""AWS Lambda handler exposing Movie Magic REST APIs via Amazon API Gateway."""

import base64
import json

from backend.auth_service import (
    AuthError,
    BackendUnavailableError,
    authenticate_user,
    get_user_profile,
    register_user,
    update_user_profile,
)
from backend.booking_service import (
    BookingError,
    create_booking,
    get_booking_by_id,
    get_bookings_for_user,
    get_occupied_seats,
)
from backend.db import get_aws_region, get_bookings_table_name, get_users_table_name


def _response(status_code, payload):
    """Build an API Gateway HTTP API / REST API JSON response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,PUT,OPTIONS",
        },
        "body": json.dumps(payload),
    }


def _parse_event(event):
    """Normalize HTTP method, path, query parameters, and JSON body across API Gateway v1 & v2."""
    request_context = event.get("requestContext") or {}
    http_meta = request_context.get("http") or {}

    method = (http_meta.get("method") or event.get("httpMethod") or "GET").upper()
    path = event.get("rawPath") or event.get("path") or "/"
    # Strip optional stage prefix (e.g., /prod/api/... -> /api/...)
    stage = request_context.get("stage")
    if stage and stage != "$default" and path.startswith(f"/{stage}/"):
        path = path[len(stage) + 1 :]

    query = event.get("queryStringParameters") or {}

    raw_body = event.get("body") or ""
    if event.get("isBase64Encoded") and raw_body:
        raw_body = base64.b64decode(raw_body).decode("utf-8")

    body = {}
    if isinstance(raw_body, dict):
        body = raw_body
    elif isinstance(raw_body, str) and raw_body.strip():
        body = json.loads(raw_body)

    return method, path.rstrip("/") or "/", query, body


def lambda_handler(event, context):
    """AWS Lambda entrypoint for Movie Magic authentication and booking APIs."""
    try:
        method, path, query, body = _parse_event(event or {})
    except json.JSONDecodeError:
        return _response(400, {"error": "Invalid JSON request body."})

    if method == "OPTIONS":
        return _response(200, {"ok": True})

    try:
        if method == "GET" and path == "/api/health":
            return _response(
                200,
                {
                    "status": "ok",
                    "service": "Movie Magic Lambda Backend",
                    "region": get_aws_region(),
                    "users_table": get_users_table_name(),
                    "bookings_table": get_bookings_table_name(),
                },
            )

        if method == "POST" and path == "/api/auth/register":
            user = register_user(
                full_name=body.get("full_name", ""),
                email=body.get("email", ""),
                password=body.get("password", ""),
                phone=body.get("phone", ""),
                city=body.get("city", "Hyderabad"),
            )
            return _response(201, {"message": "Registration successful.", "user": user})

        if method == "POST" and path == "/api/auth/login":
            user = authenticate_user(
                email=body.get("email", ""),
                password=body.get("password", ""),
            )
            return _response(200, {"message": "Login successful.", "user": user})

        if method == "GET" and path == "/api/profile":
            email = query.get("email", "")
            user = get_user_profile(email)
            if not user:
                return _response(404, {"error": "User not found."})
            return _response(200, {"user": user})

        if method in ("PUT", "POST") and path == "/api/profile":
            user = update_user_profile(
                email=body.get("email", ""),
                full_name=body.get("full_name"),
                phone=body.get("phone"),
                city=body.get("city"),
                favorite_genres=body.get("favorite_genres"),
            )
            return _response(200, {"message": "Profile updated.", "user": user})

        if method == "GET" and path == "/api/shows/seats":
            occupied = get_occupied_seats(
                movie_slug=query.get("movie_slug", ""),
                city=query.get("city", ""),
                theatre=query.get("theatre", ""),
                show_date=query.get("show_date", ""),
                showtime=query.get("showtime", ""),
            )
            return _response(200, {"occupied_seats": occupied})

        if method == "POST" and path == "/api/bookings":
            booking = create_booking(
                user_email=body.get("user_email", ""),
                movie_slug=body.get("movie_slug", ""),
                movie_title=body.get("movie_title", ""),
                movie_format=body.get("format", ""),
                city=body.get("city", ""),
                theatre=body.get("theatre", ""),
                screen=body.get("screen", ""),
                show_date=body.get("show_date", ""),
                showtime=body.get("showtime", ""),
                seats=body.get("seats", []),
                ticket_subtotal=body.get("ticket_subtotal", 0),
                convenience_fee=body.get("convenience_fee", 0),
                total_paid=body.get("total_paid", 0),
            )
            return _response(201, {"message": "Booking confirmed.", "booking": booking})

        if method == "GET" and path == "/api/bookings":
            user_email = query.get("user_email", "")
            bookings = get_bookings_for_user(user_email)
            return _response(200, {"bookings": bookings})

        if method == "GET" and path.startswith("/api/bookings/"):
            booking_id = path.split("/api/bookings/", 1)[1]
            booking = get_booking_by_id(booking_id, user_email=query.get("user_email"))
            if not booking:
                return _response(404, {"error": "Booking not found."})
            return _response(200, {"booking": booking})

        return _response(404, {"error": f"Route not found: {method} {path}"})

    except AuthError as exc:
        return _response(exc.status_code, {"error": str(exc)})
    except BookingError as exc:
        payload = {"error": str(exc)}
        conflicting = getattr(exc, "conflicting_seats", None)
        if conflicting:
            payload["conflicting_seats"] = conflicting
        return _response(exc.status_code, payload)
    except BackendUnavailableError as exc:
        return _response(exc.status_code, {"error": str(exc)})
