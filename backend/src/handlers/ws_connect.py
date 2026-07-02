"""Lambda handler for the WebSocket API `$connect` route.

Registers the new connection in DynamoDB with a TTL so any connection
that never receives a clean `$disconnect` (e.g. client crash, network
drop) is still purged automatically instead of leaking forever.
"""

from __future__ import annotations

import os
import time
from typing import Any

from infrastructure.connections_repository import ConnectionsRepository

CONNECTION_TTL_SECONDS = 4 * 60 * 60  # 4h: comfortably covers a full talk/session

_repository: ConnectionsRepository | None = None


def _get_repository() -> ConnectionsRepository:
    global _repository
    if _repository is None:
        table_name = os.environ["CONNECTIONS_TABLE_NAME"]
        _repository = ConnectionsRepository(table_name)
    return _repository


def handler(event: dict[str, Any], _context: object) -> dict[str, Any]:
    connection_id = event["requestContext"]["connectionId"]
    ttl_epoch_seconds = int(time.time()) + CONNECTION_TTL_SECONDS

    repo = _get_repository()
    repo.add(connection_id, ttl_epoch_seconds)

    return {"statusCode": 200}
