"""Пункт списка — только в группу этого же списка.

Внешний ключ проверял лишь, что группа есть где-то в базе: можно было
положить пункт в группу чужого списка, а несуществующий номер давал 500.
"""
import pytest

from tests.api_sweep import ADMIN, OTHER, ApiClient


@pytest.fixture
def api(db_session):
    with ApiClient(db_session) as client:
        yield client


def test_item_goes_only_into_group_of_same_list(api):
    owner_list = api.as_user(ADMIN).create("/lists", {"title": "Мой", "list_type": "wishlist"})["id"]
    foreign_group = api.create(f"/lists/{owner_list}/groups", {"title": "Чужая"})["id"]

    api.as_user(OTHER)
    my_list = api.create("/lists", {"title": "Свой", "list_type": "wishlist"})["id"]
    my_group = api.create(f"/lists/{my_list}/groups", {"title": "Своя"})["id"]

    r = api.post(f"/lists/{my_list}/items", {"title": "Пункт", "group_id": foreign_group})
    assert r.status_code == 400, r.text
    r = api.post(f"/lists/{my_list}/items", {"title": "Пункт", "group_id": 999_999})
    assert r.status_code == 400, r.text

    item = api.create(f"/lists/{my_list}/items", {"title": "Пункт", "group_id": my_group})["id"]
    r = api.client.patch(f"/api/v2/lists/items/{item}", json={"group_id": foreign_group})
    assert r.status_code == 400, r.text
    r = api.client.patch(f"/api/v2/lists/items/{item}", json={"group_id": None})
    assert r.status_code == 200, r.text
