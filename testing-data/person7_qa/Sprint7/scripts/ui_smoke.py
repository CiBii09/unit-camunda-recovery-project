"""Browser smoke of local built frontend and sandbox API. No real SMS."""
import os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

dest = Path(sys.argv[1]).resolve()
dest.mkdir(parents=True, exist_ok=True)
base = os.getenv("QA_FRONTEND_URL", "http://localhost:5173")
backend = os.getenv("QA_BACKEND_URL", "http://localhost:8080")
assert base.startswith("http://localhost:") and backend.startswith("http://localhost:"), "Local sandbox only"
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("QA_CHROMIUM") or None, headless=True, args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    events = []
    errors = []
    page.on("response", lambda resp: events.append((resp.url, resp.status)) if resp.url.startswith(backend) else None)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(base, wait_until="networkidle")
    expect(page.get_by_role("heading", name="Staff Help Queue (INT 04)")).to_be_visible()
    assert any("/api/help-queue?" in url and status == 200 for url, status in events), events
    assert any("/api/v1/camunda/status?" in url and status == 200 for url, status in events), events
    page.screenshot(path=str(dest / "01_staff_help_queue.png"), full_page=True)
    print("UI01 PASS — Staff Help Queue rendered; help queue and delivery status API returned 200", flush=True)
    page.get_by_role("button", name="Recovery Dashboard").click()
    expect(page.get_by_role("heading", name="System Recovery Dashboard")).to_be_visible()
    page.wait_for_load_state("networkidle")
    for endpoint in ("/health", "/api/metrics", "/api/help-queue?", "/api/v1/camunda/status?", "/api/v1/safety/status"):
        assert any(endpoint in url and status == 200 for url, status in events), (endpoint, events)
    page.screenshot(path=str(dest / "02_recovery_dashboard.png"), full_page=True)
    print("UI02 PASS — Dashboard rendered and five local API paths returned 200", flush=True)
    page.get_by_role("button", name="Staff Help Queue").click()
    expect(page.get_by_role("heading", name="Staff Help Queue (INT 04)")).to_be_visible()
    assert not errors, errors
    print("UI03 PASS — Navigation back; no uncaught JavaScript page errors", flush=True)
    for url, status in events:
        print(status, url)
    browser.close()
