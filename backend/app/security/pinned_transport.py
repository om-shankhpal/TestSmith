
import ipaddress

import anyio
import httpcore
import httpx

from httpcore._backends.auto import AutoBackend

from app.security.target_validator import (
    TargetValidationError,
    ValidatedTarget,
)


class PinnedIPNetworkBackend:
    """
    Connects only to IP addresses already approved by the target validator.

    The original hostname is retained for HTTP Host handling and TLS SNI.
    """

    def __init__(self, target: ValidatedTarget) -> None:
        self.target = target
        self.backend = AutoBackend()

    @staticmethod
    def _normalize_host(host: str) -> str:
        normalized = host.lower().rstrip(".")

        try:
            return ipaddress.ip_address(normalized).compressed
        except ValueError:
            try:
                return normalized.encode("idna").decode("ascii")
            except UnicodeError as exc:
                raise httpcore.ConnectError(
                    "Connection hostname is invalid."
                ) from exc

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        requested_host = self._normalize_host(host)
        validated_host = self._normalize_host(self.target.hostname)

        if requested_host != validated_host:
            raise httpcore.ConnectError(
                "Connection hostname does not match the validated target."
            )

        if port != self.target.port:
            raise httpcore.ConnectError(
                "Connection port does not match the validated target."
            )

        if not self.target.resolved_addresses:
            raise httpcore.ConnectError(
                "The validated target has no approved IP addresses."
            )

        last_error = None

        for address in self.target.resolved_addresses:
            try:
                approved_ip = ipaddress.ip_address(address)

                if not approved_ip.is_global:
                    raise TargetValidationError(
                        "A non-public IP address cannot be used."
                    )

                stream = await self.backend.connect_tcp(
                    host=str(approved_ip),
                    port=port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )

                try:
                    peer = stream.get_extra_info("server_addr")

                    if not peer:
                        raise httpcore.ConnectError(
                            "Unable to verify the connected peer address."
                        )

                    try:
                        peer_ip = ipaddress.ip_address(
                            str(peer[0]).split("%")[0]
                        )
                    except (ValueError, TypeError, IndexError) as exc:
                        raise httpcore.ConnectError(
                            "Connected peer address is invalid."
                        ) from exc

                    if peer_ip != approved_ip:
                        raise httpcore.ConnectError(
                            "Connected peer does not match the approved IP."
                        )

                except BaseException:
                    # Ensure cleanup also occurs if verification fails
                    # unexpectedly or the task is cancelled.
                    with anyio.CancelScope(shield=True):
                        await stream.aclose()
                    raise

                return stream

            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last_error = exc

        if last_error is not None:
            raise last_error

        raise httpcore.ConnectError(
            "Could not establish a connection to an approved IP."
        )

    async def connect_unix_socket(
        self,
        path: str,
        timeout: float | None = None,
        socket_options=None,
    ):
        raise httpcore.ConnectError(
            "Unix socket connections are not permitted."
        )

    async def sleep(self, seconds: float) -> None:
        await anyio.sleep(seconds)


class PinnedIPTransport(httpx.AsyncHTTPTransport):
    """
    HTTPX transport restricted to one previously validated target.

    - No environment proxies.
    - No automatic retries.
    - No HTTP/2 connection coalescing.
    - No connection reuse between requests.
    - TCP connections use only prevalidated IP addresses.
    """

    def __init__(self, target: ValidatedTarget) -> None:
        self.target = target

        ssl_context = httpx.create_ssl_context(
            verify=True,
            trust_env=False,
        )

        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl_context,
            max_connections=1,
            max_keepalive_connections=0,
            keepalive_expiry=0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=PinnedIPNetworkBackend(target),
        )
