"""Run pytest with all IP sockets blocked; ASGI TestClient uses in-process transport."""
import socket

def pytest_configure(config):
    original = socket.socket
    class OfflineSocket(original):
        def connect(self, address):
            if self.family in (socket.AF_INET, socket.AF_INET6):
                raise AssertionError("External IP network disabled for T26 tests")
            return super().connect(address)
        def connect_ex(self, address):
            if self.family in (socket.AF_INET, socket.AF_INET6):
                raise AssertionError("External IP network disabled for T26 tests")
            return super().connect_ex(address)
    socket.socket = OfflineSocket
