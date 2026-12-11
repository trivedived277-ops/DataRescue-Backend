
import json
import logging
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from botocore.exceptions import ClientError, BotoCoreError
from src.database import table

router = APIRouter(prefix="/api", tags=["DataRescue"])
logger = logging.getLogger(__name__)


# ---------------- DATA MODELS ----------------

class RescueData(BaseModel):
    item_id: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    content: str = Field(min_length=1, max_length=100000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class Hospital(BaseModel):
    hospital_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    location: str
    available_beds: int = Field(ge=0)
    contact: str
    emergency_available: bool = True


class Ambulance(BaseModel):
    ambulance_id: str = Field(min_length=1)
    vehicle_number: str
    driver_name: str
    contact: str
    location: str
    available: bool = True


# ---------------- DATABASE FUNCTIONS ----------------

def save_record(record):
    try:
        record = json.loads(
            json.dumps(record),
            parse_float=Decimal
        )

        table.put_item(
            Item=record,
            ConditionExpression="attribute_not_exists(RescueID)"
        )

        return record

    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=409,
                detail="Record already exists"
            )

        logger.exception("Database write failed")
        raise HTTPException(500, "Database operation failed")

    except BotoCoreError:
        logger.exception("AWS connection failed")
        raise HTTPException(503, "Database unavailable")


def get_record(rescue_id, item_id):
    try:
        response = table.get_item(
            Key={
                "RescueID": rescue_id,
                "ItemID": item_id
            },
            ConsistentRead=True
        )

        if "Item" not in response:
            raise HTTPException(404, "Record not found")

        return response["Item"]

    except (ClientError, BotoCoreError):
        logger.exception("Database read failed")
        raise HTTPException(503, "Database unavailable")


def list_records(category):
    try:
        from boto3.dynamodb.conditions import Key

        records = []

        response = table.query(
            KeyConditionExpression=Key("RescueID").eq(category)
        )

        records.extend(response.get("Items", []))

        while "LastEvaluatedKey" in response:
            response = table.query(
                KeyConditionExpression=Key("RescueID").eq(category),
                ExclusiveStartKey=response["LastEvaluatedKey"]
            )

            records.extend(response.get("Items", []))

        return records

    except (ClientError, BotoCoreError):
        logger.exception("Database query failed")
        raise HTTPException(503, "Database unavailable")


def timestamp():
    return datetime.now(timezone.utc).isoformat()


# ---------------- RESCUE DATA APIs ----------------

@router.post("/rescue/{rescue_id}/data", status_code=201)
def upload_data(rescue_id: str, data: RescueData):

    if rescue_id in ("HOSPITAL", "AMBULANCE"):
        raise HTTPException(400, "Reserved rescue ID")

    record = {
        "RescueID": rescue_id,
        "ItemID": data.item_id,
        **data.model_dump(),
        "created_at": timestamp()
    }

    return save_record(record)


@router.get("/rescue/{rescue_id}/data/{item_id}")
def retrieve_data(rescue_id: str, item_id: str):

    if rescue_id in ("HOSPITAL", "AMBULANCE"):
        raise HTTPException(400, "Reserved rescue ID")

    return get_record(rescue_id, item_id)


# ---------------- HOSPITAL APIs ----------------

@router.post("/hospitals", status_code=201)
def register_hospital(hospital: Hospital):

    record = {
        "RescueID": "HOSPITAL",
        "ItemID": hospital.hospital_id,
        **hospital.model_dump(),
        "created_at": timestamp()
    }

    return save_record(record)


@router.get("/hospitals")
def get_hospitals():
    return list_records("HOSPITAL")


@router.get("/hospitals/{hospital_id}")
def get_hospital(hospital_id: str):
    return get_record("HOSPITAL", hospital_id)


# ---------------- AMBULANCE APIs ----------------

@router.post("/ambulances", status_code=201)
def register_ambulance(ambulance: Ambulance):

    record = {
        "RescueID": "AMBULANCE",
        "ItemID": ambulance.ambulance_id,
        **ambulance.model_dump(),
        "created_at": timestamp()
    }

    return save_record(record)


@router.get("/ambulances")
def get_ambulances():
    return list_records("AMBULANCE")


@router.get("/ambulances/{ambulance_id}")
def get_ambulance(ambulance_id: str):
    return get_record("AMBULANCE", ambulance_id)
