"""API route handlers."""

from flask import Blueprint, request, jsonify
from app import db
from app.models import Task

bp = Blueprint("tasks", __name__)


@bp.route("/health")
def health():
    return jsonify({"status": "ok"})


@bp.route("/tasks", methods=["GET"])
def list_tasks():
    tasks = Task.query.all()
    # BUG: N+1 pattern - checking status individually
    result = []
    for task in tasks:
        task_dict = task.to_dict()
        # Simulate N+1: re-query each task's status
        status_check = Task.query.get(task.id)
        task_dict["is_active"] = status_check.status == "pending"
        result.append(task_dict)
    return jsonify(result)


@bp.route("/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return "Not found", 404
    return jsonify(task.to_dict())


@bp.route("/tasks", methods=["POST"])
def create_task():
    data = request.get_json()
    # BUG: No validation, returns 200 instead of 201
    task = Task(
        title=data["title"],
        description=data.get("description", ""),
    )
    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict())


@bp.route("/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return "Not found", 404
    data = request.get_json()
    if "title" in data:
        task.title = data["title"]
    if "description" in data:
        task.description = data["description"]
    if "status" in data:
        task.status = data["status"]
    db.session.commit()
    return jsonify(task.to_dict())


@bp.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return "Not found", 404
    db.session.delete(task)
    db.session.commit()
    return "", 204
