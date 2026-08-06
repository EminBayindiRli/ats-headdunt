import time

from app.matching.criteria import SearchCriteria
from app.models import SearchStats
from app.store import ResultStore


def test_put_and_get_roundtrip():
    store = ResultStore(ttl_seconds=60)
    stored = store.put(SearchCriteria(position="Java"), [], SearchStats())

    fetched = store.get(stored.id)
    assert fetched is not None
    assert fetched.criteria.position == "Java"


def test_unknown_id_returns_none():
    assert ResultStore(ttl_seconds=60).get("yok") is None


def test_expired_entry_is_dropped():
    store = ResultStore(ttl_seconds=0)
    stored = store.put(SearchCriteria(), [], SearchStats())
    time.sleep(0.01)
    assert store.get(stored.id) is None


def test_clear_empties_memory():
    store = ResultStore(ttl_seconds=60)
    store.put(SearchCriteria(), [], SearchStats())
    store.put(SearchCriteria(), [], SearchStats())

    assert store.size == 2
    assert store.clear() == 2
    assert store.size == 0
