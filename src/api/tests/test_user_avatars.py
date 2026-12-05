import pytest


@pytest.mark.parametrize(
    ("filename", "content_type", "content", "expected_type"),
    [
        ("avatar.txt", "text/plain", b"\x89PNG\r\n\x1a\nPNG data", "image/png"),
        ("avatar.bin", "image/png", b"\xff\xd8\xffJPEG data", "image/jpeg"),
        ("avatar.svg", "image/svg+xml", b"RIFF\x00\x00\x00\x00WEBPVP8 data", "image/webp"),
    ],
)
@pytest.mark.requirement("FR-012")
def test_upload_supported_signatures_and_retrieve_mime(
    client, player_headers, filename, content_type, content, expected_type
):
    uploaded = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": (filename, content, content_type)},
    )
    assert uploaded.status_code == 204

    retrieved = client.get("/api/v1/users/user_2/avatar", headers=player_headers)
    assert retrieved.status_code == 200
    assert retrieved.content == content
    assert retrieved.headers["content-type"] == expected_type
    assert retrieved.headers["x-content-type-options"] == "nosniff"
    assert retrieved.headers["cache-control"] == "private"


@pytest.mark.requirement("FR-012")
def test_upload_rejects_non_image_payload_even_when_filename_and_content_type_claim_png(client, player_headers):
    response = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": ("avatar.png", b"not an image", "image/png")},
    )
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


@pytest.mark.requirement("FR-012")
def test_upload_rejects_svg(client, player_headers):
    response = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": ("avatar.svg", b"<svg></svg>", "image/svg+xml")},
    )
    assert response.status_code == 415


@pytest.mark.requirement("FR-012")
def test_upload_rejects_files_over_one_mebibyte(client, player_headers):
    from routes.users import MAX_AVATAR_SIZE

    signature = b"\x89PNG\r\n\x1a\n"
    at_limit = signature + b"x" * (MAX_AVATAR_SIZE - len(signature))
    accepted = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": ("avatar.png", at_limit, "image/png")},
    )
    assert accepted.status_code == 204

    over_limit = signature + b"x" * (MAX_AVATAR_SIZE + 1 - len(signature))
    response = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": ("avatar.png", over_limit, "image/png")},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


@pytest.mark.requirement("FR-012")
def test_avatar_access_is_limited_to_self_and_owner(client, player_headers, master_headers, owner_headers):
    uploaded = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": ("avatar.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert uploaded.status_code == 204

    forbidden = client.get("/api/v1/users/user_2/avatar", headers=master_headers)
    assert forbidden.status_code == 403

    owner_copy = client.get("/api/v1/users/user_2/avatar", headers=owner_headers)
    assert owner_copy.status_code == 200
    assert owner_copy.content == b"\x89PNG\r\n\x1a\n"


@pytest.mark.requirement("FR-012")
def test_avatar_endpoints_require_authentication(client):
    upload = client.post(
        "/api/v1/users/me/avatar",
        files={"file": ("avatar.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert upload.status_code == 401
    assert client.get("/api/v1/users/user_2/avatar").status_code == 401
    assert client.delete("/api/v1/users/me/avatar").status_code == 401


@pytest.mark.requirement("FR-012")
def test_avatar_read_returns_not_found_without_uploaded_image(client, player_headers):
    response = client.get("/api/v1/users/user_2/avatar", headers=player_headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "AVATAR_NOT_FOUND"
    assert client.delete("/api/v1/users/me/avatar", headers=player_headers).status_code == 404
    missing_user = client.get("/api/v1/users/user_99/avatar", headers={"Authorization": "Bearer owner-token"})
    assert missing_user.status_code == 404
    assert missing_user.json()["error"]["code"] == "USER_NOT_FOUND"


@pytest.mark.requirement("FR-012")
def test_delete_avatar_clears_stored_image(client, player_headers):
    uploaded = client.post(
        "/api/v1/users/me/avatar",
        headers=player_headers,
        files={"file": ("avatar.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert uploaded.status_code == 204

    deleted = client.delete("/api/v1/users/me/avatar", headers=player_headers)
    assert deleted.status_code == 204
    assert client.get("/api/v1/users/user_2/avatar", headers=player_headers).status_code == 404


@pytest.mark.requirement("FR-012")
def test_blocked_user_cannot_access_avatar_endpoints(client, owner_headers, player_headers):
    assert client.patch("/api/v1/users/user_2", json={"is_blocked": True}, headers=owner_headers).status_code == 200

    assert client.get("/api/v1/users/user_2/avatar", headers=player_headers).status_code == 401
    assert (
        client.post(
            "/api/v1/users/me/avatar",
            headers=player_headers,
            files={"file": ("avatar.png", b"\x89PNG\r\n\x1a\n", "image/png")},
        ).status_code
        == 401
    )
