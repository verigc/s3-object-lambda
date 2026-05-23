import csv
import io
import json
import logging
import os
import urllib.request
from typing import Dict, List

import boto3

LOGGER = logging.getLogger()
LOGGER.setLevel(os.getenv("LOG_LEVEL", "INFO"))

s3_ol_client = boto3.client("s3objectlambda")


def _mask_value(value: str) -> str:
    if not value:
        return value
    if len(value) <= 3:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 3)}"


def _mask_row(row: Dict[str, str]) -> Dict[str, str]:
    row["AddressLine1"] = _mask_value(row.get("AddressLine1", ""))
    row["AddressLine2"] = _mask_value(row.get("AddressLine2", ""))
    return row


def _mask_csv_content(csv_content: str) -> str:
    input_buffer = io.StringIO(csv_content)
    reader = csv.DictReader(input_buffer)

    fieldnames: List[str] = reader.fieldnames or []
    output_buffer = io.StringIO()
    writer = csv.DictWriter(output_buffer, fieldnames=fieldnames)
    writer.writeheader()

    for row in reader:
        writer.writerow(_mask_row(row))

    return output_buffer.getvalue()


def lambda_handler(event, _context):
    LOGGER.info("Object Lambda request received")
    LOGGER.info(json.dumps(event))

    get_object_context = event["getObjectContext"]
    input_s3_url = get_object_context["inputS3Url"]
    output_route = get_object_context["outputRoute"]
    output_token = get_object_context["outputToken"]

    with urllib.request.urlopen(input_s3_url) as response:
        original_content = response.read().decode("utf-8")

    transformed_content = _mask_csv_content(original_content).encode("utf-8")

    s3_ol_client.write_get_object_response(
        Body=transformed_content,
        RequestRoute=output_route,
        RequestToken=output_token,
        ContentType="text/csv",
        StatusCode=200,
    )

    return {"statusCode": 200, "body": "CSV transformed successfully."}
