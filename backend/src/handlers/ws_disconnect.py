"""Lambda handler for the WebSocket API `$disconnect` route.

Removes the connection from DynamoDB. Deleting a key that no longer
exists is a no-op in DynamoDB, so this handler is safe to call even if
the connection was already cleaned up (e.g. by TTL expiry).
"""

from __future__ import annotations

import os
from typing import Any

from infrastructure.connections_repository import ConnectionsRepository

_repository: ConnectionsRepository | None = None


def _get_repository() -> ConnectionsRepository:
    global _repository
    if _repository is None:
        table_name = os.environ["CONNECTIONS_TABLE_NAME"]
        _repository = ConnectionsRepository(table_name)
    return _repository


def handler(event: dict[str, Any], _context: object) -> dict[str, Any]:
    connection_id = event["requestContext"]["connectionId"]

    repo = _get_repository()
    repo.remove(connection_id)

    return {"statusCode": 200}
