
import boto3
from src.config import settings

dynamodb = boto3.resource(
    "dynamodb",
    region_name=settings.aws_region
)

table = dynamodb.Table(settings.dynamodb_table)
