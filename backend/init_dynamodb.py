"""Idempotent setup script to create Movie Magic DynamoDB tables."""

from botocore.exceptions import ClientError

from backend.db import (
    get_aws_region,
    get_bookings_table_name,
    get_dynamodb_client,
    get_users_table_name,
)


def create_users_table(client):
    """Create the MovieMagicUsers table with 'email' as the partition key."""
    table_name = get_users_table_name()
    try:
        client.describe_table(TableName=table_name)
        print(f"[OK] Users table '{table_name}' already exists.")
        return
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    print(f"[CREATE] Creating Users table '{table_name}' in {get_aws_region()}...")
    client.create_table(
        TableName=table_name,
        AttributeDefinitions=[{"AttributeName": "email", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "email", "KeyType": "HASH"}],
        BillingMode="PAY_PER_REQUEST",
    )
    client.get_waiter("table_exists").wait(TableName=table_name)
    print(f"[READY] Users table '{table_name}' is active.")


def create_bookings_table(client):
    """Create the MovieMagicBookings table with composite key (pk, sk) and BookingIdIndex GSI."""
    table_name = get_bookings_table_name()
    try:
        client.describe_table(TableName=table_name)
        print(f"[OK] Bookings table '{table_name}' already exists.")
        return
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    print(f"[CREATE] Creating Bookings table '{table_name}' in {get_aws_region()}...")
    client.create_table(
        TableName=table_name,
        AttributeDefinitions=[
            {"AttributeName": "pk", "AttributeType": "S"},
            {"AttributeName": "sk", "AttributeType": "S"},
            {"AttributeName": "booking_id", "AttributeType": "S"},
        ],
        KeySchema=[
            {"AttributeName": "pk", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ],
        GlobalSecondaryIndexes=[
            {
                "IndexName": "BookingIdIndex",
                "KeySchema": [{"AttributeName": "booking_id", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            }
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    client.get_waiter("table_exists").wait(TableName=table_name)
    print(f"[READY] Bookings table '{table_name}' is active.")


def main():
    client = get_dynamodb_client()
    create_users_table(client)
    create_bookings_table(client)


if __name__ == "__main__":
    main()
