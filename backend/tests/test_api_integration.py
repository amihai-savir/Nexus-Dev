"""Integration tests for NexusOps Phase 1 API endpoints."""
import httpx
import sys

import os
BASE = os.environ.get("TEST_BASE_URL", "http://localhost:8001") + "/api/v1"
TOKEN = None
HEADERS = {}

def check(label: str, ok: bool, detail: str = ""):
    status = "PASS" if ok else "FAIL"
    print(f"  [{status}] {label}" + (f" — {detail}" if detail else ""))
    if not ok:
        check.failures += 1
    check.total += 1
check.failures = 0
check.total = 0


def test_auth():
    global TOKEN, HEADERS
    print("\n=== AUTH ===")
    # Register
    r = httpx.post(f"{BASE}/auth/register", json={
        "email": "integration@nexusops.dev", "username": "inttest",
        "full_name": "Integration Test", "password": "secret123"
    })
    check("Register user", r.status_code == 201, f"status={r.status_code}")

    # Login
    r = httpx.post(f"{BASE}/auth/login", data={"username": "inttest", "password": "secret123"})
    check("Login user", r.status_code == 200 and "access_token" in r.json(), f"status={r.status_code}")
    TOKEN = r.json()["access_token"]
    HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def test_documents():
    print("\n=== DOCUMENTS ===")
    # Create space
    r = httpx.post(f"{BASE}/documents/spaces", json={"name": "Engineering"}, headers=HEADERS)
    check("Create space", r.status_code == 201, f"status={r.status_code}")
    space_id = r.json().get("id")

    # List spaces
    r = httpx.get(f"{BASE}/documents/spaces", headers=HEADERS)
    check("List spaces", r.status_code == 200 and len(r.json()) >= 1, f"count={len(r.json())}")

    # Create section
    r = httpx.post(f"{BASE}/documents/sections", json={"name": "Architecture", "space_id": space_id}, headers=HEADERS)
    check("Create section", r.status_code == 201, f"status={r.status_code}")
    section_id = r.json().get("id")

    # Create page
    r = httpx.post(f"{BASE}/documents/pages", json={
        "title": "System Design", "content": "# Overview\nMicroservices architecture",
        "section_id": section_id
    }, headers=HEADERS)
    check("Create page", r.status_code == 201, f"status={r.status_code}")
    page_id = r.json().get("id")

    # Get page
    r = httpx.get(f"{BASE}/documents/pages/{page_id}", headers=HEADERS)
    check("Get page", r.status_code == 200 and r.json()["title"] == "System Design")

    # Update page (creates version)
    r = httpx.put(f"{BASE}/documents/pages/{page_id}", json={
        "title": "System Design v2", "content": "# Updated", "change_summary": "Major rewrite"
    }, headers=HEADERS)
    check("Update page", r.status_code == 200, f"status={r.status_code}")

    # Get versions
    r = httpx.get(f"{BASE}/documents/pages/{page_id}/versions", headers=HEADERS)
    check("Page versions", r.status_code == 200 and len(r.json()) >= 1, f"versions={len(r.json())}")


def test_work_items():
    print("\n=== WORK ITEMS ===")
    # Create board
    r = httpx.post(f"{BASE}/work/boards", json={
        "name": "Sprint Board", "board_type": "scrum", "project_key": "NX"
    }, headers=HEADERS)
    check("Create board", r.status_code == 201, f"status={r.status_code}")
    board_id = r.json().get("id")

    # Create work item
    r = httpx.post(f"{BASE}/work/items", json={
        "title": "Implement auth", "item_type": "story", "priority": "high",
        "project_key": "NX", "board_id": board_id
    }, headers=HEADERS)
    check("Create work item", r.status_code == 201, f"status={r.status_code}")
    item_id = r.json().get("id")
    item_key = r.json().get("key")

    # Get by key
    r = httpx.get(f"{BASE}/work/items/key/{item_key}", headers=HEADERS)
    check("Get item by key", r.status_code == 200 and r.json()["key"] == item_key)

    # Transition
    r = httpx.post(f"{BASE}/work/items/{item_id}/transition", json={"new_status": "in_progress"}, headers=HEADERS)
    check("Transition item", r.status_code == 200, f"status={r.status_code}")

    # List items
    r = httpx.get(f"{BASE}/work/items", params={"project_key": "NX"}, headers=HEADERS)
    check("List items", r.status_code == 200 and len(r.json()) >= 1)

    # Create sprint
    r = httpx.post(f"{BASE}/work/sprints", json={
        "name": "Sprint 1", "board_id": board_id, "goal": "Foundation"
    }, headers=HEADERS)
    check("Create sprint", r.status_code == 201, f"status={r.status_code}")


def test_links():
    print("\n=== ENTITY LINKS ===")
    # Create link (page 1 → work item 1)
    r = httpx.post(f"{BASE}/links/", json={
        "source_entity_type": "page", "source_entity_id": 1,
        "target_entity_type": "story", "target_entity_id": 1,
        "link_type": "documented_by"
    }, headers=HEADERS)
    check("Create link", r.status_code == 201, f"status={r.status_code}")

    # Get entity links
    r = httpx.get(f"{BASE}/links/entity/page/1", headers=HEADERS)
    check("Get entity links", r.status_code == 200 and len(r.json()) >= 1)

    # Connection score
    r = httpx.get(f"{BASE}/links/score/page/1", headers=HEADERS)
    check("Connection score", r.status_code == 200, f"score={r.json().get('score')}")

    # Forward trace
    r = httpx.get(f"{BASE}/links/trace/forward/page/1", headers=HEADERS)
    check("Forward trace", r.status_code == 200)

    # Backward trace
    r = httpx.get(f"{BASE}/links/trace/backward/story/1", headers=HEADERS)
    check("Backward trace", r.status_code == 200)


def test_github():
    print("\n=== GITHUB ===")
    # Register repo
    r = httpx.post(f"{BASE}/github/repos", json={
        "github_id": 12345, "full_name": "nexusops/backend",
        "name": "backend", "owner": "nexusops",
        "html_url": "https://github.com/nexusops/backend"
    }, headers=HEADERS)
    check("Register repo", r.status_code == 201, f"status={r.status_code}")

    # List repos
    r = httpx.get(f"{BASE}/github/repos", headers=HEADERS)
    check("List repos", r.status_code == 200 and len(r.json()) >= 1)

    # Get unlinked PRs
    r = httpx.get(f"{BASE}/github/unlinked-prs", headers=HEADERS)
    check("Unlinked PRs", r.status_code == 200)


def test_search():
    print("\n=== SEARCH ===")
    r = httpx.post(f"{BASE}/search/", json={"query": "System Design"}, headers=HEADERS)
    check("Search", r.status_code == 200, f"results={r.json().get('total', 0)}")


def test_governance():
    print("\n=== GOVERNANCE ===")
    # Create rule
    r = httpx.post(f"{BASE}/governance/rules", json={
        "name": "Story must have PR",
        "rule_definition": {"type": "mandatory_link", "entity_type": "story", "required_link": "pr"},
        "enforcement_mode": "soft",
        "project_key": "NX"
    }, headers=HEADERS)
    check("Create rule", r.status_code == 201, f"status={r.status_code}")

    # List rules
    r = httpx.get(f"{BASE}/governance/rules", headers=HEADERS)
    check("List rules", r.status_code == 200 and len(r.json()) >= 1)

    # List alerts
    r = httpx.get(f"{BASE}/governance/alerts", headers=HEADERS)
    check("List alerts", r.status_code == 200)

    # Project health
    r = httpx.get(f"{BASE}/governance/health/NX", headers=HEADERS)
    check("Project health", r.status_code == 200, f"score={r.json().get('connectivity_score')}")

    # Run staleness check
    r = httpx.post(f"{BASE}/governance/staleness-check", headers=HEADERS)
    check("Staleness check", r.status_code == 200)


if __name__ == "__main__":
    print("=" * 60)
    print("NexusOps Phase 1 — Integration Tests")
    print("=" * 60)

    test_auth()
    test_documents()
    test_work_items()
    test_links()
    test_github()
    test_search()
    test_governance()

    print(f"\n{'=' * 60}")
    print(f"Results: {check.total - check.failures}/{check.total} passed, {check.failures} failed")
    print("=" * 60)
    sys.exit(1 if check.failures > 0 else 0)
