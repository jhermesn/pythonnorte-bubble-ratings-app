"""Integration tests for the DynamoDB Stream broadcast Lambda handler.

Connections table is faked with moto (DynamoDB, the only AWS service this
handler touches besides API Gateway Management API, whose client is
injected as a test double directly, since no moto support for it exists).
"""

import importlib
from unittest.mock import MagicMock

import boto3
import pytest
from boto3.dynamodb.types import TypeSerializer
from moto import mock_aws

from infrastructure.apigw_client import GoneConnectionError

TABLE_NAME = "connections-broadcast-test"

_serializer = TypeSerializer()


def _stream_insert_record(comment: dict) -> dict:
    new_image = {key: _serializer.serialize(value) for key, value in comment.items()}
    return {"eventName": "INSERT", "dynamodb": {"NewImage": new_image}}


def _stream_remove_record() -> dict:
    return {"eventName": "REMOVE", "dynamodb": {}}


SAMPLE_COMMENT = {
    "comment_id": "c1",
    "name": "Ana",
    "stars": 5,
    "text": "Muito bom!",
    "created_at": "2026-01-01T00:00:00+00:00",
}


@pytest.fixture
def broadcast_module(monkeypatch):
    with mock_aws():
        monkeypatch.setenv("CONNECTIONS_TABLE_NAME", TABLE_NAME)
        monkeypatch.setenv(
            "WS_MANAGEMENT_ENDPOINT", "https://example.execute-api.us-east-1.amazonaws.com"
        )
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        dynamodb.create_table(
            TableName=TABLE_NAME,
            KeySchema=[{"AttributeName": "connection_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "connection_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )

        from handlers import broadcast

        importlib.reload(broadcast)

        fake_apigw_client = MagicMock()
        broadcast._apigw_client = fake_apigw_client

        yield broadcast, dynamodb.Table(TABLE_NAME), fake_apigw_client


class TestBroadcastHandler:
    def test_given_no_records_when_invoked_then_no_broadcast_attempted(
        self, broadcast_module
    ) -> None:
        handler, _table, fake_apigw_client = broadcast_module

        response = handler.handler({"Records": []}, None)

        assert response == {"statusCode": 200}
        fake_apigw_client.post_to_connection.assert_not_called()

    def test_given_non_insert_event_when_invoked_then_ignored(self, broadcast_module) -> None:
        handler, table, fake_apigw_client = broadcast_module
        table.put_item(Item={"connection_id": "conn-1", "ttl": 9999999999})

        handler.handler({"Records": [_stream_remove_record()]}, None)

        fake_apigw_client.post_to_connection.assert_not_called()

    def test_given_insert_with_no_active_connections_when_invoked_then_no_broadcast(
        self, broadcast_module
    ) -> None:
        handler, _table, fake_apigw_client = broadcast_module

        response = handler.handler({"Records": [_stream_insert_record(SAMPLE_COMMENT)]}, None)

        assert response == {"statusCode": 200}
        fake_apigw_client.post_to_connection.assert_not_called()

    def test_given_insert_with_active_connections_when_invoked_then_all_notified(
        self, broadcast_module
    ) -> None:
        handler, table, fake_apigw_client = broadcast_module
        table.put_item(Item={"connection_id": "conn-1", "ttl": 9999999999})
        table.put_item(Item={"connection_id": "conn-2", "ttl": 9999999999})

        handler.handler({"Records": [_stream_insert_record(SAMPLE_COMMENT)]}, None)

        assert fake_apigw_client.post_to_connection.call_count == 2
        notified_connections = {
            call.args[0] for call in fake_apigw_client.post_to_connection.call_args_list
        }
        assert notified_connections == {"conn-1", "conn-2"}
        first_payload = fake_apigw_client.post_to_connection.call_args_list[0].args[1]
        assert first_payload["type"] == "comment_created"
        assert first_payload["comment"]["comment_id"] == "c1"
        assert first_payload["comment"]["stars"] == 5

    def test_given_gone_connection_when_invoked_then_removed_and_others_still_notified(
        self, broadcast_module
    ) -> None:
        handler, table, fake_apigw_client = broadcast_module
        table.put_item(Item={"connection_id": "conn-gone", "ttl": 9999999999})
        table.put_item(Item={"connection_id": "conn-alive", "ttl": 9999999999})

        def side_effect(connection_id, _payload):
            if connection_id == "conn-gone":
                raise GoneConnectionError(connection_id)

        fake_apigw_client.post_to_connection.side_effect = side_effect

        handler.handler({"Records": [_stream_insert_record(SAMPLE_COMMENT)]}, None)

        assert "Item" not in table.get_item(Key={"connection_id": "conn-gone"})
        assert "Item" in table.get_item(Key={"connection_id": "conn-alive"})
