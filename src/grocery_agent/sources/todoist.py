from __future__ import annotations

import os

import httpx

from ..models import Item
from ..parse import parse_line
from ..report import SUMMARY_MARKER, merge_description

# Unified API v1 — the REST v2 API returns 410 Gone since 2025.
# List endpoints are paginated: {"results": [...], "next_cursor": ...}.
API = "https://api.todoist.com/api/v1"


class TodoistSource:
    """Todoist project as the grocery list. Reads open tasks, writes the
    per-item suggestion into each task's description (replacing only the
    agent's own marker lines) and maintains one summary task whose content
    starts with the summary marker."""

    def __init__(self, project: str, token_env: str = "TODOIST_API_TOKEN") -> None:
        token = os.environ.get(token_env)
        if not token:
            raise RuntimeError(
                f"Todoist token missing: set the {token_env} environment variable "
                "(Todoist → Settings → Integrations → Developer → API token)."
            )
        self.project_name = project
        self._client = httpx.Client(
            headers={"Authorization": f"Bearer {token}"}, timeout=15.0
        )
        self._project_id: str | None = None
        self._tasks: list[dict] = []

    def _paginate(self, url: str, params: dict | None = None) -> list[dict]:
        out: list[dict] = []
        cursor: str | None = None
        while True:
            q = dict(params or {})
            if cursor:
                q["cursor"] = cursor
            r = self._client.get(url, params=q)
            r.raise_for_status()
            data = r.json()
            out.extend(data.get("results") or [])
            cursor = data.get("next_cursor")
            if not cursor:
                return out

    def _project(self) -> str:
        if self._project_id is None:
            for p in self._paginate(f"{API}/projects"):
                if p["name"].strip().lower() == self.project_name.strip().lower():
                    self._project_id = p["id"]
                    break
            else:
                raise RuntimeError(f"Todoist project not found: {self.project_name!r}")
        return self._project_id

    def read_items(self) -> list[Item]:
        self._tasks = self._paginate(
            f"{API}/tasks", params={"project_id": self._project()}
        )
        out: list[Item] = []
        for t in self._tasks:
            if t["content"].strip().startswith(SUMMARY_MARKER):
                continue  # the agent's own summary task
            item = parse_line(t["content"], source_id=t["id"])
            if item is not None:
                out.append(item)
        return out

    def _task_by_id(self, task_id: str) -> dict | None:
        return next((t for t in self._tasks if t["id"] == task_id), None)

    def write_item_note(self, item: Item, note: str) -> None:
        if not item.source_id:
            return
        task = self._task_by_id(item.source_id)
        existing = task.get("description", "") if task else ""
        new_desc = merge_description(existing, note)
        if task and existing == new_desc:
            return
        r = self._client.post(
            f"{API}/tasks/{item.source_id}", json={"description": new_desc}
        )
        r.raise_for_status()

    def write_summary(self, text: str) -> None:
        # Summary task disabled for now (2026-06-12) — re-enable by removing
        # this return. The find-or-create logic below stays intact.
        return
        existing = next(
            (
                t
                for t in self._tasks
                if t["content"].strip().startswith(SUMMARY_MARKER)
            ),
            None,
        )
        if existing:
            if existing["content"] != text:
                r = self._client.post(
                    f"{API}/tasks/{existing['id']}", json={"content": text}
                )
                r.raise_for_status()
        else:
            r = self._client.post(
                f"{API}/tasks", json={"content": text, "project_id": self._project()}
            )
            r.raise_for_status()
