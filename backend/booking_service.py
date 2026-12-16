"""Movie booking creation, atomic seat locking, and retrieval via Amazon DynamoDB."""

from datetime import datetime, timezone
from decimal import Decimal
import secrets

from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from backend.auth_service import BackendUnavailableError
from backend.db import get_bookings_table, get_bookings_table_name, get_dynamodb_client


class BookingError(Exception):
    """Base error for booking validation failures."""

    status_code = 400


class SeatAlreadyBookedError(BookingError):
    """Raised when one or more requested seats are already reserved for the same show."""

    status_code = 409

    def __init__(self, message, conflicting_seats=None):
        super().__init__(message)
        self.conflicting_seats = conflicting_seats or []


def build_show_pk(movie_slug, city, theatre, show_date, showtime):
    """Build a deterministic partition key representing one specific screening."""
    parts = [
        (movie_slug or "").strip().lower(),
        (city or "").strip().lower(),
        (theatre or "").strip().lower(),
        (show_date or "").strip().lower(),
        (showtime or "").strip().lower(),
    ]
    return "SHOW#" + "#".join(parts)


def _to_plain_value(value):
    """Convert DynamoDB Decimal objects to standard Python ints/floats recursively."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, list):
        return [_to_plain_value(v) for v in value]
    if isinstance(value, dict):
        return {k: _to_plain_value(v) for k, v in value.items()}
    return value


def _normalize_booking_item(item):
    """Strip internal DynamoDB keys and convert Decimal values for template/JSON consumers."""
    plain = _to_plain_value(item)
    return {
        "booking_id": plain.get("booking_id", ""),
        "user_email": plain.get("user_email", ""),
        "movie_slug": plain.get("movie_slug", ""),
        "movie_title": plain.get("movie_title", ""),
        "format": plain.get("format", ""),
        "city": plain.get("city", ""),
        "theatre": plain.get("theatre", ""),
        "screen": plain.get("screen", ""),
        "show_date": plain.get("show_date", ""),
        "showtime": plain.get("showtime", ""),
        "seats": plain.get("seats", []),
        "ticket_subtotal": plain.get("ticket_subtotal", 0),
        "convenience_fee": plain.get("convenience_fee", 0),
        "total_paid": plain.get("total_paid", 0),
        "status": plain.get("status", "Confirmed"),
        "booked_on": plain.get("booked_on", ""),
        "created_at": plain.get("created_at", ""),
    }


def _raise_dynamo_unavailable(exc, context_message):
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "ResourceNotFoundException":
            raise BackendUnavailableError(
                f"DynamoDB table '{get_bookings_table_name()}' was not found. "
                "Create the table using AWS setup instructions first."
            ) from exc
    raise BackendUnavailableError(context_message) from exc


def get_occupied_seats(movie_slug, city, theatre, show_date, showtime):
    """Return all seats already locked in DynamoDB for a specific show."""
    show_pk = build_show_pk(movie_slug, city, theatre, show_date, showtime)
    try:
        table = get_bookings_table()
        response = table.query(
            KeyConditionExpression=Key("pk").eq(show_pk) & Key("sk").begins_with("SEAT#")
        )
    except (ClientError, NoCredentialsError, BotoCoreError) as exc:
        _raise_dynamo_unavailable(exc, "Unable to retrieve occupied seats from DynamoDB.")

    seats = [item.get("seat_code") for item in response.get("Items", []) if item.get("seat_code")]
    return sorted(set(seats))


def create_booking(
    user_email,
    movie_slug,
    movie_title,
    movie_format,
    city,
    theatre,
    screen,
    show_date,
    showtime,
    seats,
    ticket_subtotal,
    convenience_fee,
    total_paid,
):
    """Atomically reserve seats and store the confirmed booking in DynamoDB.

    Uses DynamoDB TransactWriteItems with conditional writes
    (attribute_not_exists(pk) AND attribute_not_exists(sk)) on every seat lock item
    so concurrent requests cannot double-book the same seat for the same show.
    """
    cleaned_email = (user_email or "").strip().lower()
    if not cleaned_email:
        raise BookingError("User identifier is required to create a booking.")

    unique_seats = []
    seen = set()
    for seat in seats or []:
        code = str(seat).strip().upper()
        if code and code not in seen:
            seen.add(code)
            unique_seats.append(code)

    if not unique_seats:
        raise BookingError("Please select at least one available seat.")

    if len(unique_seats) > 20:
        raise BookingError("You can book at most 20 seats in a single transaction.")

    now_utc = datetime.now(timezone.utc)
    created_at = now_utc.isoformat()
    booking_id = f"MM-{now_utc.year}-{secrets.randbelow(9000) + 1000}"
    booked_on = datetime.now().strftime("%d %b %Y, %I:%M %p")
    show_pk = build_show_pk(movie_slug, city, theatre, show_date, showtime)

    transact_items = []
    for seat_code in unique_seats:
        transact_items.append(
            {
                "Put": {
                    "TableName": get_bookings_table_name(),
                    "Item": {
                        "pk": {"S": show_pk},
                        "sk": {"S": f"SEAT#{seat_code}"},
                        "item_type": {"S": "SEAT_LOCK"},
                        "booking_id": {"S": booking_id},
                        "user_email": {"S": cleaned_email},
                        "seat_code": {"S": seat_code},
                        "movie_slug": {"S": movie_slug},
                        "city": {"S": city},
                        "theatre": {"S": theatre},
                        "show_date": {"S": show_date},
                        "showtime": {"S": showtime},
                        "created_at": {"S": created_at},
                    },
                    "ConditionExpression": "attribute_not_exists(pk) AND attribute_not_exists(sk)",
                }
            }
        )

    booking_pk = f"USER#{cleaned_email}"
    booking_sk = f"BOOKING#{created_at}#{booking_id}"
    transact_items.append(
        {
            "Put": {
                "TableName": get_bookings_table_name(),
                "Item": {
                    "pk": {"S": booking_pk},
                    "sk": {"S": booking_sk},
                    "item_type": {"S": "BOOKING"},
                    "booking_id": {"S": booking_id},
                    "user_email": {"S": cleaned_email},
                    "movie_slug": {"S": movie_slug},
                    "movie_title": {"S": movie_title},
                    "format": {"S": movie_format},
                    "city": {"S": city},
                    "theatre": {"S": theatre},
                    "screen": {"S": screen},
                    "show_date": {"S": show_date},
                    "showtime": {"S": showtime},
                    "seats": {"L": [{"S": s} for s in unique_seats]},
                    "ticket_subtotal": {"N": str(int(ticket_subtotal))},
                    "convenience_fee": {"N": str(int(convenience_fee))},
                    "total_paid": {"N": str(int(total_paid))},
                    "status": {"S": "Confirmed"},
                    "booked_on": {"S": booked_on},
                    "created_at": {"S": created_at},
                },
                "ConditionExpression": "attribute_not_exists(pk) AND attribute_not_exists(sk)",
            }
        }
    )

    try:
        client = get_dynamodb_client()
        client.transact_write_items(TransactItems=transact_items)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "TransactionCanceledException":
            reasons = exc.response.get("CancellationReasons", [])
            conflicting = [
                unique_seats[idx]
                for idx, reason in enumerate(reasons[: len(unique_seats)])
                if reason.get("Code") == "ConditionalCheckFailed"
            ]
            if conflicting:
                joined = ", ".join(conflicting)
                raise SeatAlreadyBookedError(
                    f"Seat(s) {joined} are already booked for this show. Please select different seats.",
                    conflicting_seats=conflicting,
                ) from exc
            raise SeatAlreadyBookedError(
                "One or more selected seats are no longer available for this show.",
                conflicting_seats=[],
            ) from exc
        _raise_dynamo_unavailable(exc, "Unable to store booking in AWS DynamoDB.")
    except (NoCredentialsError, BotoCoreError) as exc:
        _raise_dynamo_unavailable(exc, "AWS DynamoDB connection failed while confirming booking.")

    return {
        "booking_id": booking_id,
        "user_email": cleaned_email,
        "movie_slug": movie_slug,
        "movie_title": movie_title,
        "format": movie_format,
        "city": city,
        "theatre": theatre,
        "screen": screen,
        "show_date": show_date,
        "showtime": showtime,
        "seats": unique_seats,
        "ticket_subtotal": int(ticket_subtotal),
        "convenience_fee": int(convenience_fee),
        "total_paid": int(total_paid),
        "status": "Confirmed",
        "booked_on": booked_on,
        "created_at": created_at,
    }


def get_bookings_for_user(user_email):
    """Retrieve all confirmed bookings for a user ordered from newest to oldest."""
    cleaned_email = (user_email or "").strip().lower()
    if not cleaned_email:
        return []

    try:
        table = get_bookings_table()
        response = table.query(
            KeyConditionExpression=Key("pk").eq(f"USER#{cleaned_email}") & Key("sk").begins_with("BOOKING#"),
            ScanIndexForward=False,
        )
    except (ClientError, NoCredentialsError, BotoCoreError) as exc:
        _raise_dynamo_unavailable(exc, "Unable to retrieve bookings from AWS DynamoDB.")

    return [_normalize_booking_item(item) for item in response.get("Items", [])]


def get_booking_by_id(booking_id, user_email=None):
    """Retrieve a single booking record by booking_id via BookingIdIndex or user partition."""
    cleaned_id = (booking_id or "").strip()
    if not cleaned_id:
        return None

    try:
        table = get_bookings_table()
        response = table.query(
            IndexName="BookingIdIndex",
            KeyConditionExpression=Key("booking_id").eq(cleaned_id),
        )
        for item in response.get("Items", []):
            if item.get("item_type") == "BOOKING":
                return _normalize_booking_item(item)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        # If the GSI is missing in a minimal local table, fall back to user partition query
        if code != "ValidationException" or not user_email:
            _raise_dynamo_unavailable(exc, "Unable to fetch booking details from AWS DynamoDB.")
    except (NoCredentialsError, BotoCoreError) as exc:
        _raise_dynamo_unavailable(exc, "Unable to fetch booking details from AWS DynamoDB.")

    if user_email:
        for booking in get_bookings_for_user(user_email):
            if booking.get("booking_id") == cleaned_id:
                return booking
    return None
