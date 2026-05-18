"""Integration tests for Confluence and Jira import endpoints."""
import httpx
import io
import csv
import json
import sys
import os
import zipfile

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


def get_token():
    global TOKEN, HEADERS
    # Register + login
    httpx.post(f"{BASE}/auth/register", json={
        "email": "importer@nexusops.dev", "username": "importer",
        "full_name": "Import Tester", "password": "pass1234"
    })
    r = httpx.post(f"{BASE}/auth/login", data={"username": "importer", "password": "pass1234"})
    TOKEN = r.json()["access_token"]
    HEADERS = {"Authorization": f"Bearer {TOKEN}"}


# ===================================================================
# Jira CSV import
# ===================================================================
def build_jira_csv() -> bytes:
    """Build a realistic Jira CSV export."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Summary", "Issue key", "Issue Type", "Status", "Priority",
        "Assignee", "Reporter", "Created", "Updated", "Resolved",
        "Description", "Sprint", "Epic Link", "Labels", "Story Points",
    ])
    # Epic
    writer.writerow([
        "User Authentication", "PROJ-100", "Epic", "In Progress", "High",
        "alice", "bob", "2025-01-10", "2025-03-01", "",
        "All authentication features", "", "", "auth,security", "",
    ])
    # Stories under epic
    writer.writerow([
        "Login page", "PROJ-101", "Story", "Done", "High",
        "alice", "bob", "2025-01-15", "2025-02-01", "2025-02-01",
        "Build the login page with OAuth support", "Sprint 1", "PROJ-100", "auth,frontend", "5",
    ])
    writer.writerow([
        "JWT token refresh", "PROJ-102", "Story", "In Progress", "Medium",
        "charlie", "bob", "2025-01-20", "2025-03-01", "",
        "Implement token refresh mechanism", "Sprint 2", "PROJ-100", "auth,backend", "3",
    ])
    # Bug
    writer.writerow([
        "Login fails on Safari", "PROJ-103", "Bug", "Open", "Critical",
        "alice", "dave", "2025-02-15", "2025-02-15", "",
        "Safari users cannot log in due to cookie issue", "Sprint 2", "", "bug,browser", "2",
    ])
    # Sub-task
    writer.writerow([
        "Write login unit tests", "PROJ-104", "Sub-task", "To Do", "Low",
        "", "alice", "2025-02-20", "2025-02-20", "",
        "Unit tests for login component", "Sprint 2", "", "testing", "1",
    ])
    return buf.getvalue().encode("utf-8")


def test_jira_csv_import():
    print("\n=== JIRA CSV IMPORT ===")
    csv_data = build_jira_csv()

    r = httpx.post(
        f"{BASE}/import/jira",
        files={"file": ("jira-export.csv", csv_data, "text/csv")},
        data={"project_key": "TST"},
        headers=HEADERS,
    )
    check("Jira CSV upload", r.status_code == 200, f"status={r.status_code}")

    body = r.json()
    stats = body.get("stats", {})
    check("Jira work items imported", stats.get("work_items", 0) >= 4, f"items={stats.get('work_items')}")
    check("Jira epics found", stats.get("epics", 0) >= 1, f"epics={stats.get('epics')}")
    check("Jira sprints created", stats.get("sprints", 0) >= 1, f"sprints={stats.get('sprints')}")
    check("Jira boards created", stats.get("boards", 0) >= 1, f"boards={stats.get('boards')}")

    # Verify work items in DB
    r = httpx.get(f"{BASE}/work/items", params={"project_key": "TST", "limit": 50}, headers=HEADERS)
    items = r.json()
    check("Work items in DB", len(items) >= 5, f"count={len(items)}")

    # Verify custom_fields preserves Jira data
    epic = [i for i in items if i["item_type"] == "epic"]
    check("Epic imported", len(epic) >= 1)
    if epic:
        cf = epic[0].get("custom_fields", {})
        check("Jira key preserved", cf.get("jira_key") == "PROJ-100", f"jira_key={cf.get('jira_key')}")

    # Verify statuses mapped correctly
    done_items = [i for i in items if i["status"] == "done"]
    check("Done status mapped", len(done_items) >= 1, f"done={len(done_items)}")

    bugs = [i for i in items if i["item_type"] == "bug"]
    check("Bug type mapped", len(bugs) >= 1, f"bugs={len(bugs)}")

    # Verify story points
    items_with_sp = [i for i in items if i["story_points"] is not None and i["story_points"] > 0]
    check("Story points imported", len(items_with_sp) >= 2, f"with_sp={len(items_with_sp)}")

    # Verify labels
    items_with_labels = [i for i in items if i.get("labels") and len(i["labels"]) > 0]
    check("Labels imported", len(items_with_labels) >= 3, f"with_labels={len(items_with_labels)}")


# ===================================================================
# Jira JSON import
# ===================================================================
def build_jira_json() -> bytes:
    """Build a Jira REST API JSON search result."""
    issues = {
        "issues": [
            {
                "key": "API-1",
                "fields": {
                    "summary": "API Gateway Setup",
                    "description": "Set up the API gateway with rate limiting",
                    "issuetype": {"name": "Epic"},
                    "status": {"name": "To Do"},
                    "priority": {"name": "High"},
                    "assignee": {"displayName": "Alice"},
                    "reporter": {"displayName": "Bob"},
                    "created": "2025-03-01T10:00:00.000+0000",
                    "updated": "2025-03-15T14:00:00.000+0000",
                    "labels": ["infrastructure"],
                    "story_points": 13,
                }
            },
            {
                "key": "API-2",
                "fields": {
                    "summary": "Rate limiter middleware",
                    "description": "Implement token bucket rate limiter",
                    "issuetype": {"name": "Story"},
                    "status": {"name": "In Progress"},
                    "priority": {"name": "Medium"},
                    "assignee": {"displayName": "Charlie"},
                    "reporter": {"displayName": "Alice"},
                    "created": "2025-03-05T10:00:00.000+0000",
                    "updated": "2025-03-20T14:00:00.000+0000",
                    "sprint": {"name": "Sprint 10"},
                    "epic": {"key": "API-1"},
                    "labels": ["backend", "performance"],
                    "story_points": 5,
                }
            },
        ]
    }
    return json.dumps(issues).encode("utf-8")


def test_jira_json_import():
    print("\n=== JIRA JSON IMPORT ===")
    json_data = build_jira_json()

    r = httpx.post(
        f"{BASE}/import/jira",
        files={"file": ("jira-search.json", json_data, "application/json")},
        data={"project_key": "API"},
        headers=HEADERS,
    )
    check("Jira JSON upload", r.status_code == 200, f"status={r.status_code}")

    stats = r.json().get("stats", {})
    check("JSON work items", stats.get("work_items", 0) >= 2, f"items={stats.get('work_items')}")
    check("JSON epics", stats.get("epics", 0) >= 1, f"epics={stats.get('epics')}")


# ===================================================================
# Confluence HTML ZIP import
# ===================================================================
def build_confluence_zip() -> bytes:
    """Build a Confluence HTML export ZIP."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Engineering/index.html", "<html><body><h1>Engineering Space</h1></body></html>")
        zf.writestr("Engineering/Architecture/system-design.html",
                     "<html><body><h1>System Design</h1><p>Our microservices architecture uses event-driven patterns.</p></body></html>")
        zf.writestr("Engineering/Architecture/api-standards.html",
                     "<html><body><h1>API Standards</h1><p>All APIs follow REST conventions with OpenAPI 3.0 specs.</p></body></html>")
        zf.writestr("Engineering/Runbooks/deployment-guide.html",
                     "<html><body><h1>Deployment Guide</h1><p>Step 1: Run CI pipeline. Step 2: Deploy to staging.</p></body></html>")
        zf.writestr("Product/Roadmap/q1-plan.html",
                     "<html><body><h1>Q1 2025 Plan</h1><ul><li>Auth system</li><li>Search</li></ul></body></html>")
    return buf.getvalue()


def test_confluence_zip_import():
    print("\n=== CONFLUENCE HTML ZIP IMPORT ===")
    zip_data = build_confluence_zip()

    r = httpx.post(
        f"{BASE}/import/confluence",
        files={"file": ("confluence-export.zip", zip_data, "application/zip")},
        headers=HEADERS,
    )
    check("Confluence ZIP upload", r.status_code == 200, f"status={r.status_code}")

    stats = r.json().get("stats", {})
    check("Spaces created", stats.get("spaces", 0) >= 2, f"spaces={stats.get('spaces')}")
    check("Sections created", stats.get("sections", 0) >= 3, f"sections={stats.get('sections')}")
    check("Pages created", stats.get("pages", 0) >= 4, f"pages={stats.get('pages')}")

    # Verify spaces in DB
    r = httpx.get(f"{BASE}/documents/spaces", headers=HEADERS)
    spaces = r.json()
    space_names = [s["name"] for s in spaces]
    check("Engineering space exists", "Engineering" in space_names, f"spaces={space_names}")
    check("Product space exists", "Product" in space_names, f"spaces={space_names}")

    # Verify pages have content
    eng_space = [s for s in spaces if s["name"] == "Engineering"][0]
    r = httpx.get(f"{BASE}/documents/spaces/{eng_space['id']}/sections", headers=HEADERS)
    sections = r.json()
    check("Engineering has sections", len(sections) >= 2, f"sections={len(sections)}")

    # Check page content
    if sections:
        r = httpx.get(f"{BASE}/documents/sections/{sections[0]['id']}/pages", headers=HEADERS)
        pages = r.json()
        if pages:
            page = pages[0]
            check("Page has content", bool(page.get("content")), f"content_len={len(page.get('content', ''))}")


# ===================================================================
# Confluence XML import
# ===================================================================
def build_confluence_xml() -> bytes:
    """Build a minimal Confluence XML export."""
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<hibernate-generic>
  <object class="Space">
    <id>1</id>
    <property name="key">DEV</property>
    <property name="name">Development</property>
  </object>
  <object class="Page">
    <id>10</id>
    <property name="title">Getting Started</property>
    <property name="body"><![CDATA[<h1>Welcome</h1><p>This is the getting started guide.</p>]]></property>
    <property name="spaceKey">DEV</property>
  </object>
  <object class="Page">
    <id>11</id>
    <property name="title">Architecture Overview</property>
    <property name="body"><![CDATA[<h1>Architecture</h1><p>Microservices with event sourcing.</p>]]></property>
    <property name="spaceKey">DEV</property>
    <property name="parent"><id>10</id></property>
  </object>
</hibernate-generic>"""
    return xml.encode("utf-8")


def test_confluence_xml_import():
    print("\n=== CONFLUENCE XML IMPORT ===")
    xml_data = build_confluence_xml()

    r = httpx.post(
        f"{BASE}/import/confluence",
        files={"file": ("entities.xml", xml_data, "application/xml")},
        headers=HEADERS,
    )
    check("Confluence XML upload", r.status_code == 200, f"status={r.status_code}")

    stats = r.json().get("stats", {})
    check("XML spaces", stats.get("spaces", 0) >= 1, f"spaces={stats.get('spaces')}")
    check("XML pages", stats.get("pages", 0) >= 2, f"pages={stats.get('pages')}")


# ===================================================================
# Main
# ===================================================================
if __name__ == "__main__":
    print("=" * 60)
    print("NexusOps — Import Integration Tests")
    print("=" * 60)

    get_token()
    test_jira_csv_import()
    test_jira_json_import()
    test_confluence_zip_import()
    test_confluence_xml_import()

    print(f"\n{'=' * 60}")
    print(f"Results: {check.total - check.failures}/{check.total} passed, {check.failures} failed")
    print("=" * 60)
    sys.exit(1 if check.failures > 0 else 0)
