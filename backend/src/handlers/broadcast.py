"""Lambda handler triggered by the `comments` DynamoDB Stream.

Broadcasts every newly inserted comment to all currently connected
WebSocket clients, deleting any connection the API Gateway Management
API reports as gone (HTTP 410) instead of leaving it to linger until
its TTL expires.
"""

from __future__ import annotations

import os
from typing import Any

from boto3.dynamodb.types import TypeDeserializer

from infrastructure.apigw_client import ApiGatewayManagementClient, GoneConnectionError
from infrastructure.connections_repository import ConnectionsRepository

_deserializer = TypeDeserializer()

_connections_repo: ConnectionsRepository | None = None
_apigw_client: ApiGatewayManagementClient | None = None


def _get_connections_repo() -> ConnectionsRepository:
    global _connections_repo
    if _connections_repo is None:
        table_name = os.environ["CONNECTIONS_TABLE_NAME"]
        _connections_repo = ConnectionsRepository(table_name)
    return _connections_repo


def _get_apigw_client() -> ApiGatewayManagementClient:
    global _apigw_client
    if _apigw_client is None:
        endpoint_url = os.environ["WS_MANAGEMENT_ENDPOINT"]
        _apigw_client = ApiGatewayManagementClient(endpoint_url)
    return _apigw_client


def _deserialize_image(image: dict[str, Any]) -> dict[str, Any]:
    return {key: _deserializer.deserialize(value) for key, value in image.items()}


def _comment_payload(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "comment_created",
        "comment": {
            "comment_id": item["comment_id"],
            "name": item["name"],
            "stars": int(item["stars"]),
            "text": item["text"],
            "created_at": item["created_at"],
        },
    }


def _extract_new_comments(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payloads = []
    for record in records:
        if record.get("eventName") != "INSERT":
            continue
        new_image = record.get("dynamodb", {}).get("NewImage")
        if not new_image:
            continue
        payloads.append(_comment_payload(_deserialize_image(new_image)))
    return payloads


def handler(event: dict[str, Any], _context: object) -> dict[str, Any]:
    new_comments = _extract_new_comments(event.get("Records", []))
    if not new_comments:
        return {"statusCode": 200}

    connections_repo = _get_connections_repo()
    apigw_client = _get_apigw_client()
    connection_ids = connections_repo.list_all()

    for connection_id in connection_ids:
        for payload in new_comments:
            try:
                apigw_client.post_to_connection(connection_id, payload)
            except GoneConnectionError:
                connections_repo.remove(connection_id)
                break  # stop sending further payloads to a connection that's gone

    return {"statusCode": 200}
