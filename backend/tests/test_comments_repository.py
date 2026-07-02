"""Integration tests for CommentsRepository using moto (in-memory DynamoDB).

No mocking of our own domain objects; only the AWS I/O boundary is faked.
"""

import dataclasses

import boto3
import pytest
from moto import mock_aws

from domain.comment import new_comment
from infrastructure.comments_repository import CommentsRepository

TABLE_NAME = "comments-test"


@pytest.fixture
def dynamodb_table():
    with mock_aws():
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        dynamodb.create_table(
            TableName=TABLE_NAME,
            KeySchema=[{"AttributeName": "comment_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "comment_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        yield dynamodb


class TestCommentsRepository:
    def test_given_no_comments_when_listed_then_returns_empty_list(self, dynamodb_table) -> None:
        repo = CommentsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)

        assert repo.list_all() == []

    def test_given_one_comment_when_put_then_listed_back(self, dynamodb_table) -> None:
        repo = CommentsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)
        comment = new_comment("Ana", 5, "Muito bom!")

        repo.put(comment)
        items = repo.list_all()

        assert len(items) == 1
        assert items[0]["comment_id"] == comment.comment_id
        assert items[0]["name"] == "Ana"
        assert items[0]["stars"] == 5
        assert items[0]["text"] == "Muito bom!"

    def test_given_multiple_comments_when_listed_then_ordered_by_created_at_ascending(
        self, dynamodb_table
    ) -> None:
        repo = CommentsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)
        older = new_comment("Ana", 5, "primeiro")
        newer = new_comment("Bea", 4, "segundo")
        # Force explicit ordering regardless of wall-clock resolution.
        older = dataclasses.replace(older, created_at="2026-01-01T00:00:00+00:00")
        newer = dataclasses.replace(newer, created_at="2026-01-01T00:00:01+00:00")

        repo.put(newer)
        repo.put(older)
        items = repo.list_all()

        assert [item["comment_id"] for item in items] == [older.comment_id, newer.comment_id]
