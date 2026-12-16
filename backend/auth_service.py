"""User registration, authentication, and profile management backed by DynamoDB."""

from datetime import datetime, timezone
import re

from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from werkzeug.security import check_password_hash, generate_password_hash

from backend.db import get_users_table, get_users_table_name

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    """Base exception for authentication and user store errors."""

    status_code = 400


class DuplicateUserError(AuthError):
    """Raised when registering an email that already exists in DynamoDB."""

    status_code = 409


class InvalidCredentialsError(AuthError):
    """Raised when email or password verification fails."""

    status_code = 401


class BackendUnavailableError(Exception):
    """Raised when AWS DynamoDB cannot be reached or tables are missing."""

    status_code = 503


def _sanitize_user(item):
    """Return user data without exposing password_hash."""
    if not item:
        return None
    return {
        "email": item.get("email", ""),
        "full_name": item.get("full_name", ""),
        "phone": item.get("phone", ""),
        "city": item.get("city", "Hyderabad"),
        "favorite_genres": list(item.get("favorite_genres", ["Action", "Sci-Fi", "Thriller"])),
        "member_since": item.get("member_since", str(datetime.now(timezone.utc).year)),
        "created_at": item.get("created_at", ""),
    }


def _handle_dynamo_error(exc, context_message):
    """Translate boto3 exceptions into clean application errors."""
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "ResourceNotFoundException":
            raise BackendUnavailableError(
                f"DynamoDB table '{get_users_table_name()}' was not found. "
                "Create the table using AWS setup instructions first."
            ) from exc
    raise BackendUnavailableError(context_message) from exc


def register_user(full_name, email, password, phone="", city="Hyderabad"):
    """Validate and store a new user in DynamoDB with a Werkzeug password hash."""
    cleaned_name = (full_name or "").strip()
    cleaned_email = (email or "").strip().lower()
    cleaned_phone = (phone or "").strip() or "+91 98765 00000"
    cleaned_city = (city or "Hyderabad").strip() or "Hyderabad"
    raw_password = password or ""

    if len(cleaned_name) < 2:
        raise AuthError("Please enter your full name (at least 2 characters).")
    if not EMAIL_PATTERN.match(cleaned_email):
        raise AuthError("Please enter a valid email address.")
    if len(raw_password) < 8:
        raise AuthError("Password must be at least 8 characters long.")

    now_utc = datetime.now(timezone.utc)
    user_item = {
        "email": cleaned_email,
        "full_name": cleaned_name,
        "phone": cleaned_phone,
        "city": cleaned_city,
        "favorite_genres": ["Action", "Thriller", "Sci-Fi"],
        "password_hash": generate_password_hash(raw_password),
        "member_since": str(now_utc.year),
        "created_at": now_utc.isoformat(),
    }

    try:
        table = get_users_table()
        table.put_item(
            Item=user_item,
            ConditionExpression="attribute_not_exists(email)",
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "ConditionalCheckFailedException":
            raise DuplicateUserError("An account with this email already exists. Please log in.") from exc
        _handle_dynamo_error(exc, "Unable to register user in DynamoDB.")
    except (NoCredentialsError, BotoCoreError) as exc:
        _handle_dynamo_error(exc, "AWS DynamoDB connection failed. Configure IAM role or AWS environment.")

    return _sanitize_user(user_item)


def authenticate_user(email, password):
    """Verify user email and password against the hashed password in DynamoDB."""
    cleaned_email = (email or "").strip().lower()
    raw_password = password or ""

    if not cleaned_email or not raw_password:
        raise InvalidCredentialsError("Please enter both your email and password.")
    if not EMAIL_PATTERN.match(cleaned_email):
        raise InvalidCredentialsError("Please enter a valid email address.")

    try:
        table = get_users_table()
        response = table.get_item(Key={"email": cleaned_email})
    except (ClientError, NoCredentialsError, BotoCoreError) as exc:
        _handle_dynamo_error(exc, "Unable to verify credentials against AWS DynamoDB.")

    user = response.get("Item")
    if not user or not check_password_hash(user.get("password_hash", ""), raw_password):
        raise InvalidCredentialsError("Invalid email or password.")

    return _sanitize_user(user)


def get_user_profile(email):
    """Fetch a sanitized user profile by email from DynamoDB."""
    cleaned_email = (email or "").strip().lower()
    if not cleaned_email:
        return None

    try:
        table = get_users_table()
        response = table.get_item(Key={"email": cleaned_email})
    except (ClientError, NoCredentialsError, BotoCoreError) as exc:
        _handle_dynamo_error(exc, "Unable to load profile from AWS DynamoDB.")

    return _sanitize_user(response.get("Item"))


def update_user_profile(email, full_name=None, phone=None, city=None, favorite_genres=None):
    """Update profile preferences for an existing user in DynamoDB."""
    cleaned_email = (email or "").strip().lower()
    if not cleaned_email:
        raise AuthError("User email is required to update profile.")

    existing = get_user_profile(cleaned_email)
    if not existing:
        raise AuthError("User account not found.")

    updated_name = (full_name or "").strip() or existing["full_name"]
    updated_phone = (phone or "").strip() or existing["phone"]
    updated_city = (city or "").strip() or existing["city"]
    updated_genres = list(favorite_genres) if favorite_genres else existing["favorite_genres"]

    try:
        table = get_users_table()
        response = table.update_item(
            Key={"email": cleaned_email},
            UpdateExpression=(
                "SET full_name = :fn, phone = :ph, city = :ct, "
                "favorite_genres = :fg, updated_at = :ua"
            ),
            ExpressionAttributeValues={
                ":fn": updated_name,
                ":ph": updated_phone,
                ":ct": updated_city,
                ":fg": updated_genres,
                ":ua": datetime.now(timezone.utc).isoformat(),
            },
            ReturnValues="ALL_NEW",
        )
    except (ClientError, NoCredentialsError, BotoCoreError) as exc:
        _handle_dynamo_error(exc, "Unable to update profile in AWS DynamoDB.")

    return _sanitize_user(response.get("Attributes"))
