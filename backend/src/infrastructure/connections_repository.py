"""DynamoDB repository for active WebSocket connections.

Table schema: partition key `connection_id` (string), with a `ttl`
attribute configured as the table's TTL field so stale connections that
were never cleanly disconnected (e.g. client crash) are purged
automatically by DynamoDB.
"""

from __future__ import annotations

from typing import Any

import boto3


class ConnectionsRepository:
    def __init__(self, table_name: str, dynamodb_resource: Any = None) -> None:
        self._dynamodb = dynamodb_resource or boto3.resource("dynamodb")
        self._table = self._dynamodb.Table(table_name)

    def add(self, connection_id: str, ttl_epoch_seconds: int) -> None:
        self._table.put_item(Item={"connection_id": connection_id, "ttl": ttl_epoch_seconds})

    def remove(self, connection_id: str) -> None:
        self._table.delete_item(Key={"connection_id": connection_id})

    def list_all(self) -> list[str]:
        connection_ids: list[str] = []
        response = self._table.scan(ProjectionExpression="connection_id")
        connection_ids.extend(item["connection_id"] for item in response.get("Items", []))

        while "LastEvaluatedKey" in response:
            response = self._table.scan(
                ProjectionExpression="connection_id",
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            connection_ids.extend(item["connection_id"] for item in response.get("Items", []))

        return connection_ids
