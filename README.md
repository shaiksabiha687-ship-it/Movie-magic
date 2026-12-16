# Movie Magic — Cloud-Based Movie Ticket Booking System

**Movie Magic** is a pure HTML & CSS (zero JavaScript) Python Flask web application backed by **AWS Lambda** and **Amazon DynamoDB**.

## Project Structure

```text
.
├── app.py                     # Flask frontend routes connected to backend APIs
├── requirements.txt           # Flask & boto3 dependencies
├── .env.example               # Non-secret environment configuration template
├── backend/
│   ├── __init__.py
│   ├── db.py                  # DynamoDB client & table helpers (env vars + IAM role)
│   ├── auth_service.py        # User registration, login, profile (Werkzeug hashing)
│   ├── booking_service.py     # Atomic TransactWriteItems seat locks & booking retrieval
│   ├── lambda_handler.py      # AWS Lambda API Gateway handler
│   ├── api_client.py          # Connects Flask to API Gateway URL or local Lambda handler
│   └── init_dynamodb.py       # Idempotent DynamoDB table creation script
└── templates/                 # Pure HTML + CSS Jinja2 templates (zero JavaScript)
```

## DynamoDB Table Design

1. **`MovieMagicUsers`**
   - **Partition Key:** `email` (`String`)
   - Stores `full_name`, `phone`, `city`, `favorite_genres`, `password_hash` (Werkzeug hash), `member_since`, `created_at`.
   - Uses `ConditionExpression="attribute_not_exists(email)"` to prevent duplicate accounts.

2. **`MovieMagicBookings`**
   - **Partition Key:** `pk` (`String`)
   - **Sort Key:** `sk` (`String`)
   - **GSI (`BookingIdIndex`):** `booking_id` (`String`)
   - Stores two item types atomically via `TransactWriteItems`:
     - **Seat Locks:** `pk = SHOW#<movie>#<city>#<theatre>#<date>#<time>`, `sk = SEAT#<seat_code>` with `ConditionExpression="attribute_not_exists(pk) AND attribute_not_exists(sk)"` to prevent duplicate seat bookings for the same show.
     - **Bookings:** `pk = USER#<email>`, `sk = BOOKING#<created_at>#<booking_id>`.

## AWS Setup Steps

1. **Create the DynamoDB Tables** (via AWS CLI or `python -m backend.init_dynamodb`):
   - `MovieMagicUsers` (Partition Key: `email` `S`)
   - `MovieMagicBookings` (Partition Key: `pk` `S`, Sort Key: `sk` `S`, GSI `BookingIdIndex` on `booking_id` `S`)
2. **Create an IAM Role** for Lambda / EC2 with `dynamodb:GetItem`, `dynamodb:PutItem`, `dynamodb:UpdateItem`, and `dynamodb:Query` permissions on both tables and the `BookingIdIndex` index.
3. **Deploy AWS Lambda + API Gateway**:
   - Package `backend/` together with `werkzeug` (or a Lambda layer).
   - Set handler to `backend.lambda_handler.lambda_handler` (Python 3.12/3.13).
   - Set environment variables: `DYNAMODB_USERS_TABLE=MovieMagicUsers`, `DYNAMODB_BOOKINGS_TABLE=MovieMagicBookings` (`AWS_REGION` is provided automatically by Lambda).
   - Attach an **Amazon API Gateway** HTTP API routing `/api/{proxy+}` to the Lambda function.
4. **Configure Flask Environment Variables** (no hardcoded credentials):
   - `AWS_REGION=us-east-1`
   - `DYNAMODB_USERS_TABLE=MovieMagicUsers`
   - `DYNAMODB_BOOKINGS_TABLE=MovieMagicBookings`
   - `BACKEND_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com` *(optional; leave empty when running directly against DynamoDB via IAM role)*
   - `FLASK_SECRET_KEY=<random-secret>`
5. **Run Locally**:
   ```bash
   pip install -r requirements.txt
   python -m backend.init_dynamodb
   python app.py
   ```
