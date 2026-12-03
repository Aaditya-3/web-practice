import pytest
from httpx import ASGITransport, AsyncClient

from p02.main import app, reset_store


@pytest.fixture(autouse=True)
def clean_store():
    reset_store()
    yield
    reset_store()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def create_todo(client: AsyncClient, **overrides) -> dict:
    payload = {"title": "Default task", **overrides}
    res = await client.post("/todos", json=payload)
    assert res.status_code == 201
    return res.json()


class TestProblem4CRUD:
    async def test_list_todos_initially_empty(self, client):
        res = await client.get("/todos")
        assert res.status_code == 200
        assert res.json() == []

    async def test_create_todo_defaults(self, client):
        res = await client.post("/todos", json={"title": "Learn FastAPI"})
        assert res.status_code == 201
        assert res.json() == {
            "id": 1,
            "title": "Learn FastAPI",
            "description": None,
            "completed": False,
            "priority": 3,
        }

    async def test_create_todo_all_fields_and_auto_increment(self, client):
        first = await create_todo(client, title="First")
        res = await client.post(
            "/todos",
            json={
                "title": "Second",
                "description": "Write tests",
                "completed": True,
                "priority": 5,
            },
        )
        assert res.status_code == 201
        assert first["id"] == 1
        assert res.json() == {
            "id": 2,
            "title": "Second",
            "description": "Write tests",
            "completed": True,
            "priority": 5,
        }

    @pytest.mark.parametrize(
        "payload",
        [
            {},
            {"title": ""},
            {"title": "Bad low priority", "priority": 0},
            {"title": "Bad high priority", "priority": 6},
            {"title": "Bad priority type", "priority": "high"},
        ],
    )
    async def test_create_todo_invalid(self, client, payload):
        res = await client.post("/todos", json=payload)
        assert res.status_code == 422

    async def test_get_todo_by_id(self, client):
        created = await create_todo(client, title="Read docs", priority=2)
        res = await client.get(f"/todos/{created['id']}")
        assert res.status_code == 200
        assert res.json() == created

    async def test_get_todo_not_found(self, client):
        res = await client.get("/todos/999")
        assert res.status_code == 404

    async def test_put_replaces_entire_todo(self, client):
        created = await create_todo(
            client, title="Old", description="Keep?", completed=False, priority=2
        )
        res = await client.put(
            f"/todos/{created['id']}",
            json={"title": "Replaced", "completed": True, "priority": 4},
        )
        assert res.status_code == 200
        assert res.json() == {
            "id": created["id"],
            "title": "Replaced",
            "description": None,
            "completed": True,
            "priority": 4,
        }

    async def test_put_missing_required_fields_returns_422(self, client):
        created = await create_todo(client, title="Existing")
        res = await client.put(f"/todos/{created['id']}", json={"title": "Only title"})
        assert res.status_code == 422

    async def test_put_not_found(self, client):
        res = await client.put(
            "/todos/999",
            json={"title": "Ghost", "completed": False, "priority": 1},
        )
        assert res.status_code == 404

    async def test_patch_updates_only_provided_fields(self, client):
        created = await create_todo(
            client, title="Buy milk", description="2L", completed=False, priority=2
        )
        res = await client.patch(
            f"/todos/{created['id']}", json={"completed": True, "priority": 5}
        )
        assert res.status_code == 200
        assert res.json() == {
            "id": created["id"],
            "title": "Buy milk",
            "description": "2L",
            "completed": True,
            "priority": 5,
        }

    async def test_patch_explicit_null_clears_description(self, client):
        created = await create_todo(client, title="Task", description="Remove me")
        res = await client.patch(
            f"/todos/{created['id']}", json={"description": None}
        )
        assert res.status_code == 200
        assert res.json()["description"] is None
        assert res.json()["title"] == "Task"

    async def test_patch_empty_body_leaves_todo_unchanged(self, client):
        created = await create_todo(client, title="Steady", priority=4)
        res = await client.patch(f"/todos/{created['id']}", json={})
        assert res.status_code == 200
        assert res.json() == created

    @pytest.mark.parametrize(
        "payload",
        [
            {"title": ""},
            {"priority": 0},
            {"priority": 6},
        ],
    )
    async def test_patch_invalid_values(self, client, payload):
        created = await create_todo(client, title="Valid")
        res = await client.patch(f"/todos/{created['id']}", json=payload)
        assert res.status_code == 422

    async def test_patch_not_found(self, client):
        res = await client.patch("/todos/999", json={"completed": True})
        assert res.status_code == 404

    async def test_delete_todo(self, client):
        created = await create_todo(client, title="Temp")
        del_res = await client.delete(f"/todos/{created['id']}")
        assert del_res.status_code == 204
        assert del_res.content == b""

        get_res = await client.get(f"/todos/{created['id']}")
        assert get_res.status_code == 404

    async def test_delete_not_found(self, client):
        res = await client.delete("/todos/999")
        assert res.status_code == 404


class TestProblem5FilterSort:
    async def _seed(self, client: AsyncClient):
        await create_todo(client, title="Charlie", completed=False, priority=2)
        await create_todo(client, title="Alpha", completed=True, priority=5)
        await create_todo(client, title="Beta", completed=False, priority=4)
        await create_todo(client, title="Delta", completed=True, priority=1)

    async def test_filter_completed_true(self, client):
        await self._seed(client)
        res = await client.get("/todos", params={"completed": True})
        assert res.status_code == 200
        titles = [t["title"] for t in res.json()]
        assert titles == ["Alpha", "Delta"]

    async def test_filter_completed_false(self, client):
        await self._seed(client)
        res = await client.get("/todos", params={"completed": False})
        assert res.status_code == 200
        titles = [t["title"] for t in res.json()]
        assert titles == ["Charlie", "Beta"]

    async def test_sort_by_title_asc(self, client):
        await self._seed(client)
        res = await client.get("/todos", params={"sort": "title", "order": "asc"})
        assert res.status_code == 200
        assert [t["title"] for t in res.json()] == [
            "Alpha",
            "Beta",
            "Charlie",
            "Delta",
        ]

    async def test_sort_by_priority_desc(self, client):
        await self._seed(client)
        res = await client.get("/todos", params={"sort": "priority", "order": "desc"})
        assert res.status_code == 200
        assert [t["priority"] for t in res.json()] == [5, 4, 2, 1]

    async def test_sort_by_id_desc(self, client):
        await self._seed(client)
        res = await client.get("/todos", params={"sort": "id", "order": "desc"})
        assert res.status_code == 200
        assert [t["id"] for t in res.json()] == [4, 3, 2, 1]

    async def test_filter_and_sort_combined(self, client):
        await self._seed(client)
        res = await client.get(
            "/todos",
            params={"completed": False, "sort": "priority", "order": "desc"},
        )
        assert res.status_code == 200
        assert [t["title"] for t in res.json()] == ["Beta", "Charlie"]

    @pytest.mark.parametrize(
        "params",
        [
            {"sort": "unknown"},
            {"order": "up"},
            {"completed": "maybe"},
        ],
    )
    async def test_invalid_query_params_return_422(self, client, params):
        res = await client.get("/todos", params=params)
        assert res.status_code == 422