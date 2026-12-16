"""DynamoDB client and table configuration using environment variables."""

import os

import boto3


def get_aws_region():
    """Return the configured AWS region."""
    return os.environ.get("AWS_REGION", "us-east-1").strip() or "us-east-1"


def get_users_table_name():
    """Return the DynamoDB Users table name."""
    return os.environ.get("DYNAMODB_USERS_TABLE", "MovieMagicUsers").strip() or "MovieMagicUsers"


def get_bookings_table_name():
    """Return the DynamoDB Bookings table name."""
    name = os.environ.get("DYNAMODB_BOOKINGS_TABLE") or os.environ.get("DYNAMODB_TABLE_NAME")
    return (name or "MovieMagicBookings").strip() or "MovieMagicBookings"


def get_dynamodb_endpoint_url():
    """Return optional local DynamoDB endpoint URL (empty in AWS production)."""
    return os.environ.get("DYNAMODB_ENDPOINT_URL", "").strip()


def _client_kwargs():
    """Build boto3 client/resource kwargs without ever hardcoding credentials."""
    kwargs = {"region_name": get_aws_region()}
    endpoint_url = get_dynamodb_endpoint_url()
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    return kwargs


def get_dynamodb_resource():
    """Return a boto3 DynamoDB resource using IAM role or environment credentials."""
    return boto3.resource("dynamodb", **_client_kwargs())


def get_dynamodb_client():
    """Return a boto3 DynamoDB low-level client for atomic transactions."""
    return boto3.client("dynamodb", **_client_kwargs())


def get_users_table():
    """Return the DynamoDB Table object for Users."""
    return get_dynamodb_resource().Table(get_users_table_name())


def get_bookings_table():
    """Return the DynamoDB Table object for Bookings and Seat Locks."""
    return get_dynamodb_resource().Table(get_bookings_table_name())
