"""Durcissement : fichiers (SVG / taille / type), erreurs 500, bcrypt, débit WebSocket."""
import io
import json
import os

import pytest
from fastapi import UploadFile

from kplonmi.configs.config import PROFILE_DIR, PUBLIC_DIR
from kplonmi.utils.media_utils import sniff_image
from kplonmi.utils.server_error import _server_error
from kplonmi.utils.upload_file import FileTooLarge, FileTypeNotAllowed, save_file

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _hub_upload(client, name, content, ctype="application/octet-stream"):
    return client.post(
        "/uploads/public_group_docs_hub",
        files=[("file", (name, io.BytesIO(content), ctype))],
        data={"json_data": json.dumps({"public": True})},
    )


def _download(client, name):
    return client.post("/download", json={"name": name, "for_": "public_hub", "download": False})


class TestSaveFile:
    async def test_too_large_is_cut_and_deleted(self, tmp_path):
        up = UploadFile(file=io.BytesIO(b"x" * 5000), filename="gros.bin")
        with pytest.raises(FileTooLarge):
            await save_file(up, str(tmp_path), max_bytes=1000)
        assert os.listdir(tmp_path) == []                       # aucun fichier partiel

    async def test_blocked_extension(self, tmp_path):
        for bad in ("piege.svg", "page.HTML", "x.xhtml", "a.js"):
            with pytest.raises(FileTypeNotAllowed):
                await save_file(UploadFile(file=io.BytesIO(b"<svg/>"), filename=bad), str(tmp_path))
        assert os.listdir(tmp_path) == []

    async def test_normal_file_kept(self, tmp_path):
        _, name = await save_file(UploadFile(file=io.BytesIO(b"ok"), filename="cours.pdf"), str(tmp_path), max_bytes=10)
        assert name.endswith("__cours.pdf") and os.path.isfile(tmp_path / name)


class TestDownloadIsNeverActiveContent:
    async def test_svg_upload_refused(self, client, mk_user, as_user):
        as_user(await mk_user("mentore"))
        r = _hub_upload(client, "piege.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "image/svg+xml")
        assert r.json()["success"] is False

    async def test_too_many_files(self, client, mk_user, as_user):
        as_user(await mk_user("mentore"))
        files = [("file", (f"f{i}.txt", io.BytesIO(b"x"), "text/plain")) for i in range(6)]
        r = client.post("/uploads/public_group_docs_hub", files=files, data={"json_data": json.dumps({"public": True})})
        assert r.status_code == 413

    async def test_text_served_as_octet_stream_with_sandbox(self, client, mk_user, as_user):
        as_user(await mk_user("mentore"))
        r = _hub_upload(client, "note.txt", b"bonjour", "text/plain")
        name = next(iter(r.json()["names"].values()))["name"]
        d = _download(client, name)
        assert d.status_code == 200
        assert d.headers["content-type"].startswith("application/octet-stream")
        assert d.headers["x-content-type-options"] == "nosniff"
        assert "sandbox" in d.headers["content-security-policy"]

    async def test_real_png_served_as_image(self, client, mk_user, as_user):
        as_user(await mk_user("mentore"))
        r = _hub_upload(client, "photo.png", PNG, "image/png")
        name = next(iter(r.json()["names"].values()))["name"]
        d = _download(client, name)
        assert d.headers["content-type"] == "image/png"
        assert "sandbox" in d.headers["content-security-policy"]

    async def test_html_renamed_png_is_not_an_image(self, client, mk_user, as_user):
        """Le type vient des octets, pas du nom : du HTML nommé .png reste octet-stream."""
        as_user(await mk_user("mentore"))
        r = _hub_upload(client, "faux.png", b"<html><script>alert(1)</script></html>", "image/png")
        name = next(iter(r.json()["names"].values()))["name"]
        assert _download(client, name).headers["content-type"].startswith("application/octet-stream")


class TestProfileUpload:
    def test_real_image_ok(self, client):
        r = client.post("/auth/uploads/profile_img", files={"file": ("a.png", io.BytesIO(PNG), "image/png")})
        assert r.status_code == 200 and r.json()["success"]
        os.unlink(os.path.join(PROFILE_DIR, r.json()["name"]))

    def test_fake_image_deleted(self, client):
        before = set(os.listdir(PROFILE_DIR))
        r = client.post("/auth/uploads/profile_img", files={"file": ("a.png", io.BytesIO(b"<script>x</script>"), "image/png")})
        assert r.status_code == 415
        assert set(os.listdir(PROFILE_DIR)) == before             # rien n'est resté sur le disque

    def test_svg_refused(self, client):
        r = client.post("/auth/uploads/profile_img", files={"file": ("a.svg", io.BytesIO(b"<svg/>"), "image/svg+xml")})
        assert r.status_code == 415

    def test_too_big_refused(self, client, monkeypatch):
        import kplonmi.api.auth_router as ar
        monkeypatch.setattr(ar, "PROFILE_MAX_BYTES", 100)
        r = client.post("/auth/uploads/profile_img", files={"file": ("a.png", io.BytesIO(PNG + b"\x00" * 500), "image/png")})
        assert r.status_code == 413


def test_sniff_image(tmp_path):
    f = tmp_path / "x"
    f.write_bytes(PNG)
    assert sniff_image(str(f)) == "image/png"
    f.write_bytes(b"<svg/>")
    assert sniff_image(str(f)) == "application/octet-stream"
    assert sniff_image(str(tmp_path / "absent")) == "application/octet-stream"


def test_server_error_does_not_leak():
    e = _server_error(RuntimeError("/home/secret/kplonmi.db: SELECT * FROM users"))
    assert e.status_code == 500
    assert "secret" not in json.dumps(e.detail) and "SELECT" not in json.dumps(e.detail)
    assert e.detail["error_id"] in e.detail["message"]
