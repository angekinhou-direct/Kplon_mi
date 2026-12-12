"""Règles d'accès : hubs, téléchargements, questionnaires, limiter par utilisateur.

Lance :  pytest test_access_rules.py -v
"""
import io
import json
import os
from kplonmi.configs.config import PUBLIC_DIR, GROUP_HUB_DIR


def _upload_hub(client, public, group_id=None, name="doc.txt"):
    body = {"public": public}
    if group_id is not None:
        body["group_id"] = group_id
    return client.post(
        "/uploads/public_group_docs_hub",
        files=[("file", (name, io.BytesIO(b"contenu"), "text/plain"))],
        data={"json_data": json.dumps(body)},
    )


async def _group_with(client, as_user, admin, mentor, student):
    """Groupe de mentorat avec un mentor et un bachelier."""
    as_user(admin)
    g = client.post("/group/create", json={"name": "G"}).json()["data"]
    as_user(student)
    client.post("/group/join", json={"group_id": g["id"]})
    as_user(mentor)
    client.post("/group/join", json={"group_id": g["id"]})
    return g["id"]


class TestHubRules:

    async def test_public_hub_open_to_everyone(self, client, mk_user, as_user):
        student, other = await mk_user("mentore"), await mk_user("mentore")
        as_user(student)                                   # un bachelier peut publier en public
        assert _upload_hub(client, True).json()["success"]
        as_user(other)                                     # et tout le monde le voit
        docs = client.post("/hub/list", json={"source": "public"}).json()["data"]
        assert docs and docs[0]["sender_id"] == student.id

    async def test_group_hub_members_and_admin_only(self, client, mk_user, as_user):
        admin, mentor, student, outsider = (await mk_user("admin"), await mk_user("mentor"),
                                            await mk_user("mentore"), await mk_user("mentore"))
        gid = await _group_with(client, as_user, admin, mentor, student)
        as_user(student)
        assert _upload_hub(client, False, gid).json()["success"]
        as_user(outsider)
        assert _upload_hub(client, False, gid).status_code == 403
        assert client.post("/hub/list", json={"group_id": gid}).status_code == 403
        as_user(admin)                                      # l'admin lit et publie
        assert len(client.post("/hub/list", json={"group_id": gid}).json()["data"]) == 1
        assert _upload_hub(client, False, gid, "admin.txt").json()["success"]

    async def test_community_hub_by_role(self, client, mk_user, as_user):
        admin, mentor, student = await mk_user("admin"), await mk_user("mentor"), await mk_user("mentore")
        as_user(admin)
        c = client.post("/group/create", json={"name": "Com", "is_community": True, "community_type": "mentores"}).json()["data"]
        as_user(student)
        assert _upload_hub(client, False, c["id"]).json()["success"]
        as_user(mentor)                                     # communauté des bacheliers : pas les mentors
        assert client.post("/hub/list", json={"group_id": c["id"]}).status_code == 403

    async def test_hub_create_validates_file(self, client, mk_user, as_user):
        u = await mk_user("mentore")
        as_user(u)
        for bad in ("introuvable.txt", "../x.txt", ""):
            r = client.post("/hub/create", json={"path": bad, "source": "public"})
            assert r.status_code == 422, bad
        open(os.path.join(PUBLIC_DIR, "ac_ok.txt"), "w").write("x")
        assert client.post("/hub/create", json={"path": "ac_ok.txt", "source": "public"}).json()["success"]
        r = client.post("/hub/create", json={"path": "ac_ok.txt", "source": "public"})     # déjà enregistré
        assert r.status_code == 422


class TestDownloadRules:

    def _dl(self, client, kind, name):
        return client.post("/download", json={"name": name, "for_": kind, "download": False})

    async def test_group_hub_and_discussion_files(self, client, mk_user, as_user):
        admin, mentor, student, outsider = (await mk_user("admin"), await mk_user("mentor"),
                                            await mk_user("mentore"), await mk_user("mentore"))
        gid = await _group_with(client, as_user, admin, mentor, student)
        as_user(student)
        _upload_hub(client, False, gid)
        hub_name = client.post("/hub/list", json={"group_id": gid}).json()["data"][0]["path"]
        r = client.post("/uploads/conv_group_docs",
                        files=[("file", ("f.txt", io.BytesIO(b"hello"), "text/plain"))],
                        data={"json_data": json.dumps({"id": gid, "for_group": True, "receiver_id": []})})
        msg_name = next(iter(r.json()["names"].values()))["name"] if "name" in next(iter(r.json()["names"].values())) else None
        msgs = client.post("/message/list", json={"group_id": gid, "is_file_only": True}).json()["data"]
        msg_name = msgs[0]["path"]
        assert self._dl(client, "group_hub", hub_name).status_code == 200
        assert self._dl(client, "conv_group_doc", msg_name).status_code == 200
        as_user(outsider)
        assert self._dl(client, "group_hub", hub_name).status_code == 403
        assert self._dl(client, "conv_group_doc", msg_name).status_code == 403
        as_user(admin)
        assert self._dl(client, "group_hub", hub_name).status_code == 200
        assert self._dl(client, "conv_group_doc", msg_name).status_code == 200

    async def test_public_hub_open_and_private_conversation_closed(self, client, mk_user, as_user):
        admin, a, b, c = (await mk_user("admin"), await mk_user("mentore"),
                          await mk_user("mentore"), await mk_user("mentore"))
        as_user(a)
        _upload_hub(client, True)
        pub = client.post("/hub/list", json={"source": "public"}).json()["data"][-1]["path"]
        as_user(c)
        assert self._dl(client, "public_hub", pub).status_code == 200
        as_user(a)
        conv = client.post("/conv/create", json={"receiver_id": b.id}).json()["data"]
        client.post("/uploads/conv_group_docs",
                    files=[("file", ("p.txt", io.BytesIO(b"prive"), "text/plain"))],
                    data={"json_data": json.dumps({"id": conv["id"], "for_group": False, "receiver_id": [b.id]})})
        name = client.post("/message/list", json={"conversation_id": conv["id"], "is_file_only": True}).json()["data"][0]["path"]
        assert self._dl(client, "conv_group_doc", name).status_code == 200
        as_user(b)
        assert self._dl(client, "conv_group_doc", name).status_code == 200
        as_user(c)                                          # un tiers : non
        assert self._dl(client, "conv_group_doc", name).status_code == 403
        as_user(admin)                                      # même l'admin : conversation privée
        assert self._dl(client, "conv_group_doc", name).status_code == 403


class TestQuestionRead:

    async def test_public_group_owner_admin(self, client, mk_user, as_user):
        admin, mentor, student, outsider = (await mk_user("admin"), await mk_user("mentor"),
                                            await mk_user("mentore"), await mk_user("mentore"))
        gid = await _group_with(client, as_user, admin, mentor, student)
        body = {"items": [{"id": "q1", "text": "Note ?", "kind": "rating"}]}
        as_user(mentor)
        qg = client.post("/question/create", json={"title": "G", "group_id": gid, "questionnaire": body}).json()["data"]
        as_user(admin)
        qp = client.post("/question/create", json={"title": "P", "group_id": None, "questionnaire": body}).json()["data"]
        as_user(outsider)
        assert client.post("/question/get", json={"question_id": qp["id"]}).status_code == 200      # public
        assert client.post("/question/get", json={"question_id": qg["id"]}).status_code == 403      # pas dans le groupe
        assert [q["id"] for q in client.post("/question/list", json={}).json()["data"]] == [qp["id"]]
        for u in (student, mentor, admin):
            as_user(u)
            assert client.post("/question/get", json={"question_id": qg["id"]}).status_code == 200

    async def test_results_owner_or_admin_only(self, client, mk_user, as_user):
        admin, mentor, student = await mk_user("admin"), await mk_user("mentor"), await mk_user("mentore")
        gid = await _group_with(client, as_user, admin, mentor, student)
        as_user(admin)
        q = client.post("/question/create", json={"title": "A", "group_id": gid, "questionnaire":
                        {"items": [{"id": "q1", "text": "N", "kind": "rating"}]}}).json()["data"]
        as_user(mentor)                                     # le mentor n'est pas l'auteur : pas les résultats
        assert client.post("/question/results", json={"question_id": q["id"]}).status_code == 403


class TestLimiterKey:

    def _req(self, headers):
        from starlette.requests import Request
        return Request({"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
                        "client": ("1.2.3.4", 1), "method": "GET", "path": "/"})

    def test_user_key_and_fallback(self):
        from kplonmi.api._state import ADMIN_JWT_KEYS
        from kplonmi.utils.jwt_utils import create_token
        from kplonmi.utils.limiter import user_or_ip_key, limiter, user_limiter
        tok = create_token(data={"username": "bob"}, key=ADMIN_JWT_KEYS, exp=600, not_before=0)
        assert user_or_ip_key(self._req({"Authorization": f"Bearer {tok}"})) == "user:bob"
        assert user_or_ip_key(self._req({})) == "ip:1.2.3.4"
        assert user_or_ip_key(self._req({"Authorization": "Bearer faux.token.ici"})) == "ip:1.2.3.4"
        assert limiter is user_limiter
