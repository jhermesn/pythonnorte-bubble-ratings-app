"""Thin wrapper around the API Gateway Management API client.

Isolates the raw boto3 client + error-translation logic (HTTP 410 = the
connection is gone) behind a small interface that's easy to test and to
swap in the broadcast handler.
"""

from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.exceptions import ClientError


class GoneConnectionError(Exception):
    """Raised when the target WebSocket connection is no longer valid (HTTP 410)."""

    def __init__(self, connection_id: str) -> None:
        self.connection_id = connection_id
        super().__init__(f"connection {connection_id} is gone")


class ApiGatewayManagementClient:
    def __init__(self, endpoint_url: str, client: Any = None) -> None:
        self._client = client or boto3.client("apigatewaymanagementapi", endpoint_url=endpoint_url)

    def post_to_connection(self, connection_id: str, payload: dict[str, Any]) -> None:
        try:
            self._client.post_to_connection(
                ConnectionId=connection_id,
                Data=json.dumps(payload).encode("utf-8"),
            )
        except ClientError as exc:
            status_code = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status_code == 410:
                raise GoneConnectionError(connection_id) from exc
            raise
