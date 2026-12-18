"""WebSocket transport shared by relay clients and pairing."""

import socket
from contextlib import suppress
from functools import partial

from websockets.sync.client import ClientConnection, connect


class RelayConnection(ClientConnection):
    def handshake(self, *args, **kwargs):
        try:
            return super().handshake(*args, **kwargs)
        except Exception:
            # websockets joins its reader after a failed upgrade. Its selector
            # wakeup can't interrupt a reader already blocked inside TLS recv.
            with suppress(OSError):
                self.socket.shutdown(socket.SHUT_RDWR)
            raise


connect_relay = partial(connect, create_connection=RelayConnection)
