"""DynamoDB repository for comments.

Table schema: partition key `comment_id` (string) only. Given the expected
scale of this app (a single conference talk demo, a few dozen comments at
most), a full table Scan followed by an in-memory sort is simpler and more
readable than introducing a GSI just to get chronological ordering; this
is revisited only if the access pattern changes.
"""

from __future__ import annotations

from typing import Any

import boto3

from domain.comment import Comment


class CommentsRepository:
    def __init__(self, table_name: str, dynamodb_resource: Any = None) -> None:
        self._dynamodb = dynamodb_resource or boto3.resource("dynamodb")
        self._table = self._dynamodb.Table(table_name)

    def put(self, comment: Comment) -> None:
        self._table.put_item(
            Item={
                "comment_id": comment.comment_id,
                "name": comment.name,
                "stars": comment.stars,
                "text": comment.text,
                "created_at": comment.created_at,
            }
        )

    def list_all(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        response = self._table.scan()
        items.extend(response.get("Items", []))

        while "LastEvaluatedKey" in response:
            response = self._table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response.get("Items", []))

        return sorted(items, key=lambda item: item["created_at"])
