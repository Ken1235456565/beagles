import socket

import pytest
from pytest_socket import SocketBlockedError, SocketConnectBlockedError

from pipeline.backends import LlamaServerBackend


def test_external_network_blocked_in_fast_tests():
    with pytest.raises((SocketBlockedError, SocketConnectBlockedError)):
        socket.create_connection(("93.184.215.14", 80), timeout=1)


def test_inference_backend_refuses_non_local_host():
    with pytest.raises(ValueError):
        LlamaServerBackend("http://example.com:8080", {})
