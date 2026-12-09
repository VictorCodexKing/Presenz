"""Web router: QR code + LAN-URL discovery for reaching the app from a phone.

The QR encodes the root URL of the unified web app (one login, role-based). Scanning it on
a phone that shares the server's Wi-Fi opens the same site used in the browser.
"""
import socket

from fastapi import APIRouter, Request, Response

from app.core.config import settings

router = APIRouter(tags=["web"])


def _detect_lan_ip() -> str | None:
    """Best-effort detection of this host's primary LAN IPv4 address.

    Opens a UDP socket toward a public IP (no packets are actually sent) so the OS picks the
    outbound interface, then reads its local address. Returns None if detection fails.
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    return None


@router.get(f"{settings.api_v1_prefix}/web/checkin-qr", include_in_schema=False)
def checkin_qr(request: Request) -> Response:
    """Return an SVG QR code that encodes the app's root URL.

    Uses the detected LAN IP so a phone on the same Wi-Fi can open it; falls back to the host
    the request came in on. SVG keeps it dependency-light (no Pillow needed).
    """
    import qrcode
    import qrcode.image.svg

    port = request.url.port or (443 if request.url.scheme == "https" else 80)
    lan_ip = _detect_lan_ip()
    if lan_ip:
        host = f"{lan_ip}:{port}" if port not in (80, 443) else lan_ip
        base = f"{request.url.scheme}://{host}"
    else:
        base = f"{request.url.scheme}://{request.url.netloc}"

    url = f"{base}/"
    img = qrcode.make(url, image_factory=qrcode.image.svg.SvgImage, box_size=10, border=2)

    import io

    buf = io.BytesIO()
    img.save(buf)
    return Response(content=buf.getvalue(), media_type="image/svg+xml")


@router.get(f"{settings.api_v1_prefix}/web/server-info")
def server_info(request: Request) -> dict[str, str | None]:
    """Return the best base URL for reaching the app (used to build the QR link)."""
    port = request.url.port or (443 if request.url.scheme == "https" else 80)
    lan_ip = _detect_lan_ip()
    scheme = request.url.scheme

    if lan_ip:
        # Omit the default port for cleaner URLs; include it otherwise.
        host = f"{lan_ip}:{port}" if port not in (80, 443) else lan_ip
        lan_url = f"{scheme}://{host}"
    else:
        lan_url = None

    return {
        "lan_url": lan_url,
        "request_base": f"{scheme}://{request.url.netloc}",
    }
