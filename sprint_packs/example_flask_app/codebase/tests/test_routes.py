"""Tests for the task API."""


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_create_task(client, db):
    resp = client.post("/tasks", json={"title": "Test task"})
    # BUG: This currently passes because it checks 200, but should be 201
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["title"] == "Test task"


def test_get_task(client, db):
    # Create a task first
    client.post("/tasks", json={"title": "My task"})
    resp = client.get("/tasks/1")
    assert resp.status_code == 200
    assert resp.get_json()["title"] == "My task"


def test_get_task_not_found(client, db):
    resp = client.get("/tasks/999")
    assert resp.status_code == 404


def test_list_tasks(client, db):
    client.post("/tasks", json={"title": "Task 1"})
    client.post("/tasks", json={"title": "Task 2"})
    resp = client.get("/tasks")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 2


def test_update_task(client, db):
    client.post("/tasks", json={"title": "Original"})
    resp = client.put("/tasks/1", json={"title": "Updated"})
    assert resp.status_code == 200
    assert resp.get_json()["title"] == "Updated"


def test_delete_task(client, db):
    client.post("/tasks", json={"title": "To delete"})
    resp = client.delete("/tasks/1")
    assert resp.status_code == 204
    resp = client.get("/tasks/1")
    assert resp.status_code == 404
