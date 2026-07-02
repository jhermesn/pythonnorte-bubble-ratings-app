"""Integration tests for the WebSocket $disconnect Lambda handler.

Uses moto to fake DynamoDB, the only external I/O boundary.
"""

import importlib

import boto3
import pytest
from moto import mock_aws

TABLE_NAME = "connections-disconnect-test"


def _disconnect_event(connection_id: str) -> dict:
    return {"requestContext": {"connectionId": connection_id, "routeKey": "$disconnect"}}


@pytest.fixture
def handler_module(monkeypatch):
    with mock_aws():
        monkeypatch.setenv("CONNECTIONS_TABLE_NAME", TABLE_NAME)
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        dynamodb.create_table(
            TableName=TABLE_NAME,
            KeySchema=[{"AttributeName": "connection_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "connection_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )

        from handlers import ws_disconnect

        importlib.reload(ws_disconnect)
        yield ws_disconnect, dynamodb


class TestWsDisconnectHandler:
    def test_given_existing_connection_when_disconnect_then_removed(self, handler_module) -> None:
        handler, dynamodb = handler_module
        table = dynamodb.Table(TABLE_NAME)
        table.put_item(Item={"connection_id": "conn-1", "ttl": 9999999999})

        response = handler.handler(_disconnect_event("conn-1"), None)

        assert response == {"statusCode": 200}
        assert "Item" not in table.get_item(Key={"connection_id": "conn-1"})

    def test_given_unknown_connection_when_disconnect_then_no_error(self, handler_module) -> None:
        handler, _dynamodb = handler_module

        response = handler.handler(_disconnect_event("does-not-exist"), None)

        assert response == {"statusCode": 200}
