"""Integration tests for ConnectionsRepository using moto (in-memory DynamoDB)."""

import time

import boto3
import pytest
from moto import mock_aws

from infrastructure.connections_repository import ConnectionsRepository

TABLE_NAME = "connections-test"


@pytest.fixture
def dynamodb_table():
    with mock_aws():
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        dynamodb.create_table(
            TableName=TABLE_NAME,
            KeySchema=[{"AttributeName": "connection_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "connection_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        yield dynamodb


class TestConnectionsRepository:
    def test_given_no_connections_when_listed_then_returns_empty_list(self, dynamodb_table) -> None:
        repo = ConnectionsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)

        assert repo.list_all() == []

    def test_given_connection_added_when_listed_then_returned(self, dynamodb_table) -> None:
        repo = ConnectionsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)
        ttl = int(time.time()) + 3600

        repo.add("conn-1", ttl)

        assert repo.list_all() == ["conn-1"]

    def test_given_connection_removed_when_listed_then_not_returned(self, dynamodb_table) -> None:
        repo = ConnectionsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)
        ttl = int(time.time()) + 3600
        repo.add("conn-1", ttl)
        repo.add("conn-2", ttl)

        repo.remove("conn-1")

        assert repo.list_all() == ["conn-2"]

    def test_given_removing_nonexistent_connection_when_removed_then_no_error(
        self, dynamodb_table
    ) -> None:
        repo = ConnectionsRepository(TABLE_NAME, dynamodb_resource=dynamodb_table)

        repo.remove("does-not-exist")

        assert repo.list_all() == []
