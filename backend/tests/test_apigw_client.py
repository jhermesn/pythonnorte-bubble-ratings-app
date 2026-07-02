"""Unit tests for the apigw_client wrapper (mocks the boto3 client itself,
since this is the external I/O boundary, and moto does not emulate
apigatewaymanagementapi post_to_connection)."""

from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from infrastructure.apigw_client import ApiGatewayManagementClient, GoneConnectionError


def _client_error(status_code: int) -> ClientError:
    return ClientError(
        {"Error": {"Code": "Test"}, "ResponseMetadata": {"HTTPStatusCode": status_code}},
        "PostToConnection",
    )


class TestApiGatewayManagementClient:
    def test_given_valid_connection_when_posted_then_calls_boto_client(self) -> None:
        boto_client = MagicMock()
        client = ApiGatewayManagementClient("https://example.com", client=boto_client)

        client.post_to_connection("conn-1", {"hello": "world"})

        boto_client.post_to_connection.assert_called_once()
        call_kwargs = boto_client.post_to_connection.call_args.kwargs
        assert call_kwargs["ConnectionId"] == "conn-1"
        assert b'"hello": "world"' in call_kwargs["Data"]

    def test_given_gone_connection_when_posted_then_raises_gone_connection_error(self) -> None:
        boto_client = MagicMock()
        boto_client.post_to_connection.side_effect = _client_error(410)
        client = ApiGatewayManagementClient("https://example.com", client=boto_client)

        with pytest.raises(GoneConnectionError):
            client.post_to_connection("conn-1", {"hello": "world"})

    def test_given_other_client_error_when_posted_then_reraises(self) -> None:
        boto_client = MagicMock()
        boto_client.post_to_connection.side_effect = _client_error(500)
        client = ApiGatewayManagementClient("https://example.com", client=boto_client)

        with pytest.raises(ClientError):
            client.post_to_connection("conn-1", {"hello": "world"})
