"""Communautés permanentes (mentors / mentorés) + hachage bcrypt(sha256) asynchrone."""
import pytest

from kplonmi.managers.models import CommunityType
from kplonmi.utils.crypto_utils import acheckpw, ahashpw, checkpw, hashpw

pytestmark = pytest.mark.asyncio


async def test_default_communities_created_once(manager):
    first = await manager.ensure_default_communities()
    again = await manager.ensure_default_communities()          # idempotent
    types = {g.community_type for g in first}
    assert types == {CommunityType.MENTORS, CommunityType.MENTORES}
    assert [g.id for g in first] == [g.id for g in again]
    coms = await manager.list_groups(limit=None, is_community=True)
    assert len(coms) == 2


async def test_password_hash_sha_then_bcrypt_in_thread():
    long_pw = "é" * 100                       # > 72 octets : plus tronqué grâce au SHA-256
    h = await ahashpw(long_pw)
    assert await acheckpw(long_pw, h)
    assert not await acheckpw("é" * 99, h)
    assert checkpw("abc", hashpw("abc")) and not checkpw("abd", hashpw("abc"))
