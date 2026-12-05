import pytest

from store import GAMES, ROOMS


@pytest.mark.requirement("US-002")
def test_list_rooms_sorted_by_id_with_pagination(client):
    body = client.get("/api/v1/rooms").json()
    assert [r["id"] for r in body["items"]] == ["room_1", "room_2", "room_3"]
    assert body["pagination"] == {"limit": 20, "offset": 0, "total": 3, "has_more": False}


@pytest.mark.requirement("US-002")
def test_list_rooms_page_boundaries(client):
    page = client.get("/api/v1/rooms", params={"limit": 2, "offset": 1}).json()
    assert [r["id"] for r in page["items"]] == ["room_2", "room_3"]
    assert page["pagination"]["has_more"] is False
    first = client.get("/api/v1/rooms", params={"limit": 2}).json()
    assert first["pagination"]["has_more"] is True


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
@pytest.mark.requirement("US-002")
def test_list_rooms_rejects_invalid_pagination(client, params):
    assert client.get("/api/v1/rooms", params=params).status_code == 400


@pytest.mark.requirement("US-002")
def test_get_room_returns_capacity_and_status(client):
    assert client.get("/api/v1/rooms/room_2").json() == {
        "id": "room_2",
        "name": "Зала «Лабіринт»",
        "capacity": 6,
        "is_blocked": False,
    }


@pytest.mark.requirement("US-002")
def test_get_room_unknown_returns_404(client):
    response = client.get("/api/v1/rooms/room_99")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ROOM_NOT_FOUND"


@pytest.mark.requirement("US-002")
def test_get_room_malformed_id_returns_400(client):
    assert client.get("/api/v1/rooms/hall_1").status_code == 400


@pytest.mark.requirement("US-002")
def test_room_bookings_lists_game_slots_with_end_time(client):
    body = client.get("/api/v1/rooms/room_1/bookings").json()
    assert body["room_id"] == "room_1"
    assert body["is_blocked"] is False
    assert len(body["bookings"]) == 1
    booking = body["bookings"][0]
    assert booking["game_id"] == "game_1"
    assert booking["starts_at"].startswith("2026-10-10T18:00:00")
    assert booking["ends_at"].startswith("2026-10-10T21:00:00")


@pytest.mark.requirement("US-002")
def test_room_bookings_empty_for_free_room(client):
    assert client.get("/api/v1/rooms/room_3/bookings").json()["bookings"] == []


@pytest.mark.requirement("US-002")
def test_room_bookings_are_sorted_by_start_time(client, owner_headers, game_payload):
    game_payload.update(room_id="room_1", starts_at="2026-10-09T10:00:00Z")
    assert client.post("/api/v1/games", json=game_payload, headers=owner_headers).status_code == 201
    bookings = client.get("/api/v1/rooms/room_1/bookings").json()["bookings"]
    assert [b["game_id"] for b in bookings] == ["game_3", "game_1"]


@pytest.mark.requirement("US-002")
def test_room_bookings_unknown_room_returns_404(client):
    assert client.get("/api/v1/rooms/room_99/bookings").status_code == 404


@pytest.mark.requirement("US-003", "SEC-002")
def test_block_room_requires_owner(client, master_headers, player_headers):
    assert client.patch("/api/v1/rooms/room_3", json={"is_blocked": True}, headers=master_headers).status_code == 403
    assert client.patch("/api/v1/rooms/room_3", json={"is_blocked": True}, headers=player_headers).status_code == 403
    assert client.patch("/api/v1/rooms/room_3", json={"is_blocked": True}).status_code == 401
    assert ROOMS["room_3"].is_blocked is False


@pytest.mark.requirement("US-003")
def test_block_room_without_games_succeeds(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_3", json={"is_blocked": True}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["is_blocked"] is True
    assert ROOMS["room_3"].is_blocked is True


@pytest.mark.requirement("US-003")
def test_block_room_with_games_returns_409(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_1", json={"is_blocked": True}, headers=owner_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ROOM_HAS_GAMES"
    assert ROOMS["room_1"].is_blocked is False


@pytest.mark.requirement("US-003")
def test_unblock_room_with_games_is_allowed(client, owner_headers):
    ROOMS["room_1"] = ROOMS["room_1"].model_copy(update={"is_blocked": True})
    response = client.patch("/api/v1/rooms/room_1", json={"is_blocked": False}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["is_blocked"] is False


@pytest.mark.requirement("US-003")
def test_block_room_becomes_free_after_games_are_deleted(client, owner_headers):
    del GAMES["game_1"]
    response = client.patch("/api/v1/rooms/room_1", json={"is_blocked": True}, headers=owner_headers)
    assert response.status_code == 200


@pytest.mark.requirement("US-003")
def test_block_room_requires_is_blocked_field(client, owner_headers):
    assert client.patch("/api/v1/rooms/room_3", json={}, headers=owner_headers).status_code == 400


@pytest.mark.requirement("MAINT-001")
def test_owner_changes_room_name_and_capacity(client, owner_headers):
    response = client.patch(
        "/api/v1/rooms/room_3", json={"name": "Нова «Таверна»", "capacity": 7}, headers=owner_headers
    )
    assert response.status_code == 200
    assert response.json() == {"id": "room_3", "name": "Нова «Таверна»", "capacity": 7, "is_blocked": False}
    # Зміна збережена в БД: наступний запит бачить нові значення.
    assert client.get("/api/v1/rooms/room_3").json()["name"] == "Нова «Таверна»"
    assert client.get("/api/v1/rooms/room_3").json()["capacity"] == 7
    assert ROOMS["room_3"].capacity == 7


@pytest.mark.requirement("MAINT-001")
def test_patch_room_name_only_keeps_other_fields(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_3", json={"name": "Бібліотека"}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json() == {"id": "room_3", "name": "Бібліотека", "capacity": 5, "is_blocked": False}


@pytest.mark.requirement("MAINT-001")
def test_patch_room_capacity_only_keeps_other_fields(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_3", json={"capacity": 9}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json() == {"id": "room_3", "name": "Кімната «Таверна»", "capacity": 9, "is_blocked": False}


@pytest.mark.requirement("MAINT-001")
def test_patch_room_name_is_trimmed(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_3", json={"name": "  Підвал  "}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Підвал"


@pytest.mark.requirement("MAINT-001")
def test_patch_room_can_combine_name_and_block(client, owner_headers):
    response = client.patch(
        "/api/v1/rooms/room_3", json={"name": "Закрита зала", "is_blocked": True}, headers=owner_headers
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Закрита зала"
    assert response.json()["is_blocked"] is True


@pytest.mark.requirement("MAINT-001", "SEC-002")
def test_patch_room_name_and_capacity_require_owner(client, master_headers, player_headers):
    body = {"name": "Хакнута", "capacity": 99}
    assert client.patch("/api/v1/rooms/room_3", json=body, headers=master_headers).status_code == 403
    assert client.patch("/api/v1/rooms/room_3", json=body, headers=player_headers).status_code == 403
    assert client.patch("/api/v1/rooms/room_3", json=body).status_code == 401
    assert ROOMS["room_3"].name == "Кімната «Таверна»"
    assert ROOMS["room_3"].capacity == 5


@pytest.mark.parametrize(
    "body",
    [
        {"capacity": 0},
        {"capacity": -3},
        {"capacity": "багато"},
        {"capacity": 2.5},
        {"name": ""},
        {"name": "   "},
        {"name": "я" * 101},
        {"name": None},
        {"capacity": None},
        {"is_blocked": None},
        {"title": "зайве поле"},
    ],
)
@pytest.mark.requirement("MAINT-001")
def test_patch_room_rejects_invalid_values(client, owner_headers, body):
    response = client.patch("/api/v1/rooms/room_3", json=body, headers=owner_headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert ROOMS["room_3"].name == "Кімната «Таверна»"
    assert ROOMS["room_3"].capacity == 5


@pytest.mark.requirement("MAINT-001")
def test_patch_room_empty_body_returns_400(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_3", json={}, headers=owner_headers)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.requirement("MAINT-001")
def test_patch_room_unknown_room_returns_404(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_99", json={"name": "Немає"}, headers=owner_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ROOM_NOT_FOUND"


@pytest.mark.requirement("MAINT-001")
def test_patch_room_capacity_below_existing_game_returns_409(client, owner_headers):
    # У room_1 є game_1 з max_players = 5.
    response = client.patch("/api/v1/rooms/room_1", json={"capacity": 4}, headers=owner_headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ROOM_CAPACITY_BELOW_GAMES"
    assert ROOMS["room_1"].capacity == 8


@pytest.mark.requirement("MAINT-001")
def test_patch_room_capacity_equal_to_game_limit_is_allowed(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_1", json={"capacity": 5}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["capacity"] == 5


@pytest.mark.requirement("MAINT-001")
def test_patch_room_rename_works_when_room_has_games(client, owner_headers):
    response = client.patch("/api/v1/rooms/room_1", json={"name": "Зала «Вогонь»"}, headers=owner_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Зала «Вогонь»"


@pytest.mark.requirement("MAINT-001")
def test_renamed_room_is_visible_in_calendar(client, owner_headers):
    client.patch("/api/v1/rooms/room_2", json={"name": "Нове ім'я", "capacity": 4}, headers=owner_headers)
    rooms = {item["room_id"]: item for item in client.get("/api/v1/rooms/calendar").json()["rooms"]}
    assert rooms["room_2"]["name"] == "Нове ім'я"
    assert rooms["room_2"]["capacity"] == 4


@pytest.mark.requirement("MAINT-001", "US-002")
def test_new_capacity_is_used_when_creating_games(client, owner_headers, game_payload):
    client.patch("/api/v1/rooms/room_3", json={"capacity": 3}, headers=owner_headers)
    response = client.post("/api/v1/games", json=game_payload, headers=owner_headers)  # max_players = 4
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ROOM_CAPACITY_EXCEEDED"
    client.patch("/api/v1/rooms/room_3", json={"capacity": 4}, headers=owner_headers)
    assert client.post("/api/v1/games", json=game_payload, headers=owner_headers).status_code == 201
