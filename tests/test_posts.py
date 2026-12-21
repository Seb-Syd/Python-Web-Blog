import pytest
from httpx import AsyncClient

from tests.conftest import auth_header, create_test_user, login_user


@pytest.mark.anyio  # decorator that allows async test functions
async def test_get_posts_empty(
    client: AsyncClient,
):  # pytest fixture injection - retrieves client implementation from conftest.py without any imports
    response = await client.get("/api/posts")

    assert response.status_code == 200
    data = response.json()
    assert data["posts"] == []
    assert data["total"] == 0
    assert data["has_more"] is False


@pytest.mark.anyio
async def test_get_post_not_found(client: AsyncClient):
    response = await client.get("/api/posts/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Post not found"


## Test Create Post Success
@pytest.mark.anyio
async def test_create_post_success(client: AsyncClient):
    user = await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    response = await client.post(
        "/api/posts",
        json={"title": "My First Post", "content": "This is the content"},
        headers=headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "My First Post"
    assert data["content"] == "This is the content"
    assert data["user_id"] == user["id"]
    assert "id" in data
    assert "date_posted" in data
    assert data["author"]["username"] == "testuser"


## Test Create Post Unauthorized
@pytest.mark.anyio
async def test_create_post_unauthorized(client: AsyncClient):
    response = await client.post(
        "/api/posts",
        json={"title": "Test Post", "content": "Test content"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


## Test Update Post Success
@pytest.mark.anyio
async def test_update_post_success(client: AsyncClient):
    await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    response = await client.post(
        "/api/posts",
        json={"title": "Original Title", "content": "Original content"},
        headers=headers,
    )
    post_id = response.json()["id"]

    response = await client.patch(
        f"/api/posts/{post_id}",
        json={"title": "Updated Title"},
        headers=headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Updated Title"
    assert data["content"] == "Original content"


## Test Update Post Wrong User
@pytest.mark.anyio
async def test_update_post_wrong_user(client: AsyncClient):
    await create_test_user(client, username="user1", email="user1@example.com")
    token1 = await login_user(client, email="user1@example.com")

    response = await client.post(
        "/api/posts",
        json={"title": "User 1's Post", "content": "Only user 1 can edit this"},
        headers=auth_header(token1),
    )
    post_id = response.json()["id"]

    await create_test_user(client, username="user2", email="user2@example.com")
    token2 = await login_user(client, email="user2@example.com")

    response = await client.patch(
        f"/api/posts/{post_id}",
        json={"title": "Hacked Title"},
        headers=auth_header(token2),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Not authorised to update this post"

    ## Test Pagination


@pytest.mark.anyio
async def test_get_posts_with_pagination(client: AsyncClient):
    await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    for i in range(5):
        response = await client.post(
            "/api/posts",
            json={"title": f"Post {i}", "content": f"Content for post {i}"},
            headers=headers,
        )
        assert response.status_code == 201

    response = await client.get("/api/posts")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["posts"]) == 5
    assert data["has_more"] is False

    response = await client.get("/api/posts?limit=2")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["posts"]) == 2
    assert data["has_more"] is True

    response = await client.get("/api/posts?skip=2&limit=2")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["posts"]) == 2
    assert data["skip"] == 2
    assert data["limit"] == 2


## Test Like and Unlike Post
@pytest.mark.anyio
async def test_like_and_unlike_post(client: AsyncClient):
    await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    post_response = await client.post(
        "/api/posts",
        json={"title": "Likeable Post", "content": "Like me!"},
        headers=headers,
    )
    post_id = post_response.json()["id"]
    assert post_response.json()["likes"] == 0

    # Like the post
    like_response = await client.post(f"/api/posts/{post_id}/like", headers=headers)
    assert like_response.status_code == 200
    assert like_response.json() == {
        "post_id": post_id,
        "likes": 1,
        "liked": True,
    }

    # Verify post endpoint reflects updated like count
    get_response = await client.get(f"/api/posts/{post_id}")
    assert get_response.status_code == 200
    assert get_response.json()["likes"] == 1

    # Unlike the post
    unlike_response = await client.post(f"/api/posts/{post_id}/like", headers=headers)
    assert unlike_response.status_code == 200
    assert unlike_response.json() == {
        "post_id": post_id,
        "likes": 0,
        "liked": False,
    }


## Test Like Post Multiple Users
@pytest.mark.anyio
async def test_like_post_multiple_users(client: AsyncClient):
    await create_test_user(client, username="user1", email="user1@example.com")
    token1 = await login_user(client, email="user1@example.com")

    post_response = await client.post(
        "/api/posts",
        json={"title": "Popular Post", "content": "Everyone likes this"},
        headers=auth_header(token1),
    )
    post_id = post_response.json()["id"]

    await create_test_user(client, username="user2", email="user2@example.com")
    token2 = await login_user(client, email="user2@example.com")

    # User 1 likes
    res1 = await client.post(
        f"/api/posts/{post_id}/like",
        headers=auth_header(token1),
    )
    assert res1.status_code == 200
    assert res1.json()["likes"] == 1

    # User 2 likes
    res2 = await client.post(
        f"/api/posts/{post_id}/like",
        headers=auth_header(token2),
    )
    assert res2.status_code == 200
    assert res2.json()["likes"] == 2

    # User 1 unlikes
    res3 = await client.post(
        f"/api/posts/{post_id}/like",
        headers=auth_header(token1),
    )
    assert res3.status_code == 200
    assert res3.json() == {"post_id": post_id, "likes": 1, "liked": False}


## Test Like Post Unauthorized
@pytest.mark.anyio
async def test_like_post_unauthorized(client: AsyncClient):
    response = await client.post("/api/posts/1/like")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


## Test Like Post Not Found
@pytest.mark.anyio
async def test_like_post_not_found(client: AsyncClient):
    await create_test_user(client)
    token = await login_user(client)

    response = await client.post(
        "/api/posts/999/like",
        headers=auth_header(token),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Post not found"


## Test Get Current User Likes
@pytest.mark.anyio
async def test_get_current_user_likes(client: AsyncClient):
    await create_test_user(client)
    token = await login_user(client)
    headers = auth_header(token)

    post1 = (
        await client.post(
            "/api/posts",
            json={"title": "Post 1", "content": "Content 1"},
            headers=headers,
        )
    ).json()
    post2 = (
        await client.post(
            "/api/posts",
            json={"title": "Post 2", "content": "Content 2"},
            headers=headers,
        )
    ).json()

    # Initially no likes
    response = await client.get("/api/users/me/likes", headers=headers)
    assert response.status_code == 200
    assert response.json() == []

    # Like both posts
    await client.post(f"/api/posts/{post1['id']}/like", headers=headers)
    await client.post(f"/api/posts/{post2['id']}/like", headers=headers)

    response = await client.get("/api/users/me/likes", headers=headers)
    assert response.status_code == 200
    assert set(response.json()) == {post1["id"], post2["id"]}

    # Unlike post 1
    await client.post(f"/api/posts/{post1['id']}/like", headers=headers)

    response = await client.get("/api/users/me/likes", headers=headers)
    assert response.status_code == 200
    assert response.json() == [post2["id"]]


## Test Get Current User Likes Unauthorized
@pytest.mark.anyio
async def test_get_current_user_likes_unauthorized(client: AsyncClient):
    response = await client.get("/api/users/me/likes")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"
