import csv
import io
import logging
import os
from typing import Dict, List

import boto3

LOGGER = logging.getLogger()
LOGGER.setLevel(os.getenv("LOG_LEVEL", "INFO"))

s3_client = boto3.client("s3")
DATA_BUCKET = os.environ["DATA_BUCKET"]
DATA_KEY = os.environ["DATA_KEY"]


def _mask_value(value: str) -> str:
    if not value:
        return value
    if len(value) <= 3:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 3)}"


def _mask_csv_content(csv_content: str) -> str:
    input_buffer = io.StringIO(csv_content)
    reader = csv.reader(input_buffer)
    output_buffer = io.StringIO()
    writer = csv.writer(output_buffer)

    try:
        header = next(reader)
        writer.writerow(header)
        addr1_idx = header.index("AddressLine1")
        addr2_idx = header.index("AddressLine2")
    except (StopIteration, ValueError):
        return csv_content

    for row in reader:
        if len(row) > addr1_idx:
            row[addr1_idx] = _mask_value(row[addr1_idx])
        if len(row) > addr2_idx:
            row[addr2_idx] = _mask_value(row[addr2_idx])
        writer.writerow(row)

    return output_buffer.getvalue()


def lambda_handler(event, _context):
    raw_path = event.get("path", "")
    LOGGER.info("Request path: %s", raw_path)

    response = s3_client.get_object(Bucket=DATA_BUCKET, Key=DATA_KEY)
    raw_csv = response["Body"].read().decode("utf-8")

    # External endpoint exposes a masked view. Internal endpoint returns raw CSV.
    if raw_path.endswith("/external/person.csv"):
        body = _mask_csv_content(raw_csv)
    else:
        body = raw_csv

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "text/csv; charset=utf-8",
            "Cache-Control": "no-store",
        },
        "body": body,
    }
