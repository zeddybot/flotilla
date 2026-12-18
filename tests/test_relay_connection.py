"""Relay cleanup while the socket reader is waiting for more transport data."""

import socket
import threading
from concurrent.futures import ThreadPoolExecutor, wait

import pytest
from websockets.sync.client import ClientConnection

from slack_conductor.relay_connection import connect_relay


def test_failed_handshake_returns_while_peer_remains_open(monkeypatch):
    reading = threading.Event()
    read_interrupted = threading.Event()

    class BufferedSocket(socket.socket):
        def recv(self, size):
            # Like TLS waiting for the rest of a record after select was readable.
            reading.set()
            read_interrupted.wait()
            return b""

        def shutdown(self, how):
            super().shutdown(how)
            if how == socket.SHUT_RDWR:
                read_interrupted.set()

    def timed_out(self, *args, **kwargs):
        assert reading.wait(5)
        raise TimeoutError("opening handshake expired")

    monkeypatch.setattr(ClientConnection, "handshake", timed_out)
    local, peer = socket.socketpair()
    with ThreadPoolExecutor(1) as executor, peer, BufferedSocket(fileno=local.detach()) as sock:
        peer.sendall(b"x")
        attempt = executor.submit(connect_relay, "ws://localhost", sock=sock, proxy=None)
        try:
            done, _ = wait([attempt], timeout=5)
            assert attempt in done, "handshake cleanup is still waiting for the peer"
            with pytest.raises(TimeoutError, match="opening handshake expired"):
                attempt.result()
        finally:
            read_interrupted.set()
