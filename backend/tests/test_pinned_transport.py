import httpcore
import pytest

from app.security.pinned_transport import PinnedIPNetworkBackend
from app.security.target_validator import ValidatedTarget


class FakeStream:
    def __init__(self, peer_address):
        self.peer_address = peer_address
        self.closed = False

    def get_extra_info(self, info):
        if info == "server_addr":
            return self.peer_address
        return None

    async def aclose(self):
        self.closed = True


@pytest.fixture
def target():
    return ValidatedTarget(
        url="https://api.example.com",
        hostname="api.example.com",
        port=443,
        resolved_addresses=("93.184.216.34",),
    )


@pytest.mark.anyio
async def test_connects_to_prevalidated_ip(target, monkeypatch):
    backend = PinnedIPNetworkBackend(target)

    connected_hosts = []
    fake_stream = FakeStream(("93.184.216.34", 443))

    async def fake_connect_tcp(**kwargs):
        connected_hosts.append(kwargs["host"])
        return fake_stream

    monkeypatch.setattr(
        backend.backend,
        "connect_tcp",
        fake_connect_tcp,
    )

    stream = await backend.connect_tcp(
        host="api.example.com",
        port=443,
    )

    assert connected_hosts == ["93.184.216.34"]
    assert stream is fake_stream


@pytest.mark.anyio
async def test_rejects_different_hostname(target):
    backend = PinnedIPNetworkBackend(target)

    with pytest.raises(httpcore.ConnectError):
        await backend.connect_tcp(
            host="attacker.example.com",
            port=443,
        )


@pytest.mark.anyio
async def test_rejects_different_port(target):
    backend = PinnedIPNetworkBackend(target)

    with pytest.raises(httpcore.ConnectError):
        await backend.connect_tcp(
            host="api.example.com",
            port=8443,
        )


@pytest.mark.anyio
async def test_rejects_mismatched_peer_ip(target, monkeypatch):
    backend = PinnedIPNetworkBackend(target)

    fake_stream = FakeStream(("1.1.1.1", 443))

    async def fake_connect_tcp(**kwargs):
        return fake_stream

    monkeypatch.setattr(
        backend.backend,
        "connect_tcp",
        fake_connect_tcp,
    )

    with pytest.raises(httpcore.ConnectError):
        await backend.connect_tcp(
            host="api.example.com",
            port=443,
        )

    assert fake_stream.closed is True


@pytest.mark.anyio
async def test_rejects_missing_peer_information(target, monkeypatch):
    backend = PinnedIPNetworkBackend(target)

    fake_stream = FakeStream(None)

    async def fake_connect_tcp(**kwargs):
        return fake_stream

    monkeypatch.setattr(
        backend.backend,
        "connect_tcp",
        fake_connect_tcp,
    )

    with pytest.raises(httpcore.ConnectError):
        await backend.connect_tcp(
            host="api.example.com",
            port=443,
        )

    assert fake_stream.closed is True


@pytest.mark.anyio
async def test_rejects_non_public_address(target, monkeypatch):
    backend = PinnedIPNetworkBackend(target)

    backend.target = ValidatedTarget(
        url="https://api.example.com",
        hostname="api.example.com",
        port=443,
        resolved_addresses=("127.0.0.1",),
    )

    async def unexpected_connection(**kwargs):
        pytest.fail("A non-public address must never be connected.")

    monkeypatch.setattr(
        backend.backend,
        "connect_tcp",
        unexpected_connection,
    )

    with pytest.raises(ValueError):
        await backend.connect_tcp(
            host="api.example.com",
            port=443,
        )


@pytest.mark.anyio
async def test_closes_stream_when_peer_address_is_malformed(target, monkeypatch):
    backend = PinnedIPNetworkBackend(target)

    fake_stream = FakeStream(("not-an-ip-address", 443))

    async def fake_connect_tcp(**kwargs):
        return fake_stream

    monkeypatch.setattr(
        backend.backend,
        "connect_tcp",
        fake_connect_tcp,
    )

    with pytest.raises(httpcore.ConnectError):
        await backend.connect_tcp(
            host="api.example.com",
            port=443,
        )

    assert fake_stream.closed is True


@pytest.mark.anyio
async def test_closes_stream_when_peer_inspection_raises(target, monkeypatch):
    backend = PinnedIPNetworkBackend(target)

    class BrokenStream(FakeStream):
        def get_extra_info(self, info):
            raise RuntimeError("Simulated peer inspection failure")

    fake_stream = BrokenStream(None)

    async def fake_connect_tcp(**kwargs):
        return fake_stream

    monkeypatch.setattr(
        backend.backend,
        "connect_tcp",
        fake_connect_tcp,
    )

    with pytest.raises(RuntimeError):
        await backend.connect_tcp(
            host="api.example.com",
            port=443,
        )

    assert fake_stream.closed is True
