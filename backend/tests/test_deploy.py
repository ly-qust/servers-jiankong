from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_systemd_unit_allows_psutil_network_collection() -> None:
    unit = (PROJECT_ROOT / "deploy" / "server-monitor.service").read_text(
        encoding="utf-8"
    )

    address_family_line = next(
        line for line in unit.splitlines() if line.startswith("RestrictAddressFamilies=")
    )
    allowed = set(address_family_line.partition("=")[2].split())

    assert {"AF_UNIX", "AF_INET", "AF_INET6", "AF_NETLINK"} <= allowed
    assert "ExecStart=/opt/server-monitor/.venv/bin/python -m app serve" in unit
