from io import BytesIO, StringIO
from types import SimpleNamespace

from app import __main__


def test_password_stdin_strips_windows_powershell_bom(monkeypatch):
    monkeypatch.setattr(
        __main__.sys, "stdin", StringIO("\ufeffStrong-Monitor-2026!\r\n")
    )

    assert __main__.read_password_from_stdin() == "Strong-Monitor-2026!"


def test_password_stdin_decodes_utf8_bom_before_console_encoding(monkeypatch):
    password = "安全密码-Monitor-2026!"
    stream = SimpleNamespace(
        buffer=BytesIO(b"\xef\xbb\xbf" + f"{password}\r\n".encode()),
        encoding="gbk",
    )
    monkeypatch.setattr(__main__.sys, "stdin", stream)

    assert __main__.read_password_from_stdin() == password
