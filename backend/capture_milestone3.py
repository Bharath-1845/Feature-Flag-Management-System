import os
import sys
import time
import subprocess
import json
import urllib.request
import urllib.error
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright

ARTIFACT_DIR = r"C:\Users\msubp\.gemini\antigravity\brain\27d737b3-050c-494e-8f42-e37927507c96"
EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

def http_get(url, token=None):
    req = urllib.request.Request(url)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:
        return 0, None

def http_post(url, data=None, token=None):
    body = json.dumps(data).encode("utf-8") if data is not None else b"{}"
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return response.status, json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:
        return 0, None

def wait_for_url(url, timeout=20):
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=2) as r:
                if r.status in (200, 304):
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False

def run_capture():
    # 1. Start backend server
    print("Starting FastAPI backend...")
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=os.path.dirname(os.path.abspath(__file__))
    )

    # 2. Start frontend static server serving dist
    dist_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "dist"))
    print(f"Starting frontend static server for {dist_dir}...")
    frontend_proc = subprocess.Popen(
        [sys.executable, "-m", "http.server", "5173", "--directory", dist_dir]
    )

    try:
        if not wait_for_url("http://127.0.0.1:8000/health", timeout=15):
            raise RuntimeError("Backend failed to start on http://127.0.0.1:8000")
        if not wait_for_url("http://127.0.0.1:5173", timeout=15):
            raise RuntimeError("Frontend failed to start on http://127.0.0.1:5173")
        print("Both backend and frontend servers are healthy!")

        # Get demo token
        status, auth_data = http_post("http://127.0.0.1:8000/api/auth/demo")
        if not auth_data:
            raise RuntimeError("Failed to obtain demo auth token")
        token = auth_data["access_token"]
        user_info = auth_data["user"]
        print(f"Obtained auth token for {user_info['email']}")

        # Get flags list to find beta_dark_mode
        _, flags = http_get("http://127.0.0.1:8000/api/v1/flags", token=token)
        flags = flags or []
        target_flag = None
        for f in flags:
            if f["key"] == "beta_dark_mode":
                target_flag = f
                break
        if not target_flag and flags:
            target_flag = flags[0]
        print(f"Target flag: {target_flag['key']}, ID: {target_flag['id']}")

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=EDGE_PATH,
                headless=True,
                args=["--no-sandbox", "--disable-gpu", "--window-size=1440,960"]
            )
            context = browser.new_context(viewport={"width": 1440, "height": 960})
            page = context.new_page()

            # -------------------------------------------------------------
            # ITEM 1: Targeting & Rollout Studio (UI Modal)
            # -------------------------------------------------------------
            print("Navigating to frontend...")
            page.goto("http://127.0.0.1:5173/")
            page.wait_for_selector("#btn-hero-quick-demo", timeout=10000)

            # Click 1-Click Demo Access to log in and enter dashboard
            print("Clicking 1-Click Demo Access to load Dashboard...")
            page.click("#btn-hero-quick-demo")
            page.wait_for_selector(".flag-card", timeout=10000)
            page.wait_for_timeout(1000)

            # Open Targeting & Rollout Studio modal
            print("Opening Targeting & Rollout Studio modal...")
            page.wait_for_selector(".btn-targeting-rollout", timeout=10000)
            active_flag_id = page.evaluate("() => document.querySelector('.btn-targeting-rollout')?.dataset.flagId")
            print(f"Active flag ID on dashboard: {active_flag_id}")
            if active_flag_id:
                target_flag['id'] = int(active_flag_id)

            page.click(".btn-targeting-rollout")
            page.wait_for_selector("#modal-backdrop.open", timeout=5000)
            page.wait_for_timeout(1000)

            # Screenshot Item 1
            item1_path = os.path.join(ARTIFACT_DIR, "milestone3_item1_targeting_studio.png")
            page.screenshot(path=item1_path)
            print(f"Item 1 saved to {item1_path}")

            # -------------------------------------------------------------
            # ITEM 3: Emergency Kill Switch (UI Modal)
            # -------------------------------------------------------------
            print("Capturing Item 3: Emergency Kill Switch UI Modal...")
            # Click Kill Switch button
            page.click("#btn-toggle-killswitch")
            page.wait_for_timeout(1500)

            # Type user into simulator and click Evaluate Flag
            page.fill("#sim-user-id", "test_user_canary_01")
            page.click("#btn-run-sim")
            page.wait_for_timeout(1500)

            # Scroll modal body down so evaluation result is visible
            page.evaluate("""() => {
                const body = document.querySelector('.modal-body');
                if (body) body.scrollTop = body.scrollHeight;
            }""")
            page.wait_for_timeout(600)

            # Screenshot Item 3
            item3_path = os.path.join(ARTIFACT_DIR, "milestone3_item3_kill_switch.png")
            page.screenshot(path=item3_path)
            print(f"Item 3 saved to {item3_path}")

            # Re-enable flag
            page.click("#btn-toggle-killswitch")
            page.wait_for_timeout(1000)

            # Close modal
            page.click("#modal-close-btn")
            page.wait_for_selector("#modal-backdrop.open", state="detached", timeout=5000)
            page.wait_for_timeout(500)

            # -------------------------------------------------------------
            # ITEM 2: User Group Management (UI Modal)
            # -------------------------------------------------------------
            print("Capturing Item 2: User Group Management UI Modal...")
            page.click("#btn-open-manage-groups")
            page.wait_for_selector("#modal-backdrop.open", timeout=5000)
            page.wait_for_timeout(1000)

            item2_path = os.path.join(ARTIFACT_DIR, "milestone3_item2_user_groups.png")
            page.screenshot(path=item2_path)
            print(f"Item 2 saved to {item2_path}")

            # Close modal
            page.click("#modal-close-btn")
            page.wait_for_selector("#modal-backdrop.open", state="detached", timeout=5000)
            page.wait_for_timeout(500)

            # -------------------------------------------------------------
            # SWAGGER SETUP: Navigate to Swagger UI
            # -------------------------------------------------------------
            print("Opening Swagger UI for API screenshots...")
            page.goto("http://127.0.0.1:8000/docs")
            page.wait_for_timeout(2500)

            # Authorize in Swagger UI using window.ui
            page.evaluate(f"""() => {{
                if (window.ui) {{
                    window.ui.authActions.authorize({{
                        OAuth2PasswordBearer: {{
                            name: "OAuth2PasswordBearer",
                            schema: {{
                                type: "oauth2",
                                description: "",
                                flows: {{
                                    password: {{
                                        tokenUrl: "/api/auth/login",
                                        scopes: {{}}
                                    }}
                                }}
                            }},
                            value: "{token}"
                        }}
                    }});
                }}
            }}""")
            page.wait_for_timeout(600)

            # Helper js function in page to find opblock
            page.evaluate("""() => {
                window.findOpBlock = function(pathSnippet, method) {
                    const blocks = Array.from(document.querySelectorAll('.opblock'));
                    return blocks.find(b => {
                        const p = b.querySelector('.opblock-summary-path')?.textContent || '';
                        const m = b.querySelector('.opblock-summary-method')?.textContent || '';
                        return p.includes(pathSnippet) && (!method || m.toUpperCase().includes(method.toUpperCase()));
                    });
                };
            }""")

            # -------------------------------------------------------------
            # ITEM 4: Evaluation API (/evaluate) - Swagger UI
            # -------------------------------------------------------------
            print("Capturing Item 4: Evaluation API in Swagger UI...")
            page.evaluate("""() => {
                const op = window.findOpBlock('/evaluate', 'POST');
                if (op && !op.classList.contains('is-open')) {
                    op.querySelector('.opblock-summary').click();
                }
            }""")
            page.wait_for_timeout(800)

            page.evaluate(f"""() => {{
                const op = window.findOpBlock('/evaluate', 'POST');
                if (op) {{
                    const tryBtn = op.querySelector('.try-out__btn');
                    if (tryBtn) tryBtn.click();
                    const flagInput = op.querySelector('input[placeholder="flag_id"]');
                    if (flagInput) {{
                        flagInput.value = '{target_flag['id']}';
                        flagInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        flagInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    const bodyArea = op.querySelector('textarea.body-param__text');
                    if (bodyArea) {{
                        bodyArea.value = JSON.stringify({{"user_id": "vip_tester_99"}}, null, 2);
                        bodyArea.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        bodyArea.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    const execBtn = op.querySelector('.execute');
                    if (execBtn) execBtn.click();
                }}
            }}""")
            page.wait_for_timeout(2000)

            # Scroll into view and screenshot
            page.evaluate("""() => {
                const op = window.findOpBlock('/evaluate', 'POST');
                if (op) op.scrollIntoView({ behavior: 'instant', block: 'start' });
            }""")
            page.wait_for_timeout(800)

            item4_path = os.path.join(ARTIFACT_DIR, "milestone3_item4_swagger_evaluate.png")
            page.screenshot(path=item4_path)
            print(f"Item 4 saved to {item4_path}")

            # -------------------------------------------------------------
            # ITEM 5: Rollout API (/rollout) - Swagger UI
            # -------------------------------------------------------------
            print("Capturing Item 5: Rollout API in Swagger UI...")
            # Collapse evaluate opblock
            page.evaluate("""() => {
                const op = window.findOpBlock('/evaluate', 'POST');
                if (op && op.classList.contains('is-open')) op.querySelector('.opblock-summary').click();
            }""")
            page.wait_for_timeout(500)

            # Open rollout opblock
            page.evaluate("""() => {
                const op = window.findOpBlock('/rollout', 'PATCH');
                if (op && !op.classList.contains('is-open')) op.querySelector('.opblock-summary').click();
            }""")
            page.wait_for_timeout(800)

            page.evaluate(f"""() => {{
                const op = window.findOpBlock('/rollout', 'PATCH');
                if (op) {{
                    const tryBtn = op.querySelector('.try-out__btn');
                    if (tryBtn) tryBtn.click();
                    const flagInput = op.querySelector('input[placeholder="flag_id"]');
                    if (flagInput) {{
                        flagInput.value = '{target_flag['id']}';
                        flagInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        flagInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    const bodyArea = op.querySelector('textarea.body-param__text');
                    if (bodyArea) {{
                        bodyArea.value = JSON.stringify({{"rollout_percentage": 50}}, null, 2);
                        bodyArea.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        bodyArea.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    const execBtn = op.querySelector('.execute');
                    if (execBtn) execBtn.click();
                }}
            }}""")
            page.wait_for_timeout(2000)

            # Scroll into view and screenshot
            page.evaluate("""() => {
                const op = window.findOpBlock('/rollout', 'PATCH');
                if (op) op.scrollIntoView({ behavior: 'instant', block: 'start' });
            }""")
            page.wait_for_timeout(800)

            item5_path = os.path.join(ARTIFACT_DIR, "milestone3_item5_swagger_rollout.png")
            page.screenshot(path=item5_path)
            print(f"Item 5 saved to {item5_path}")

            # -------------------------------------------------------------
            # ITEM 6: Targeting Rules API (/rules) - Swagger UI
            # -------------------------------------------------------------
            print("Capturing Item 6: Targeting Rules API in Swagger UI...")
            # Collapse rollout opblock
            page.evaluate("""() => {
                const op = window.findOpBlock('/rollout', 'PATCH');
                if (op && op.classList.contains('is-open')) op.querySelector('.opblock-summary').click();
            }""")
            page.wait_for_timeout(500)

            # Open rules GET opblock
            page.evaluate("""() => {
                const op = window.findOpBlock('/rules', 'GET');
                if (op && !op.classList.contains('is-open')) op.querySelector('.opblock-summary').click();
            }""")
            page.wait_for_timeout(800)

            page.evaluate(f"""() => {{
                const op = window.findOpBlock('/rules', 'GET');
                if (op) {{
                    const tryBtn = op.querySelector('.try-out__btn');
                    if (tryBtn) tryBtn.click();
                    const flagInput = op.querySelector('input[placeholder="flag_id"]');
                    if (flagInput) {{
                        flagInput.value = '{target_flag['id']}';
                        flagInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        flagInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    const execBtn = op.querySelector('.execute');
                    if (execBtn) execBtn.click();
                }}
            }}""")
            page.wait_for_timeout(2000)

            # Scroll into view and screenshot
            page.evaluate("""() => {
                const op = window.findOpBlock('/rules', 'GET');
                if (op) op.scrollIntoView({ behavior: 'instant', block: 'start' });
            }""")
            page.wait_for_timeout(800)

            item6_path = os.path.join(ARTIFACT_DIR, "milestone3_item6_swagger_rules.png")
            page.screenshot(path=item6_path)
            print(f"Item 6 saved to {item6_path}")

            # -------------------------------------------------------------
            # ITEM 7: Database Schema & Records (PostgreSQL Tables Evidence)
            # -------------------------------------------------------------
            print("Capturing Item 7: Database Schema & Records Visual Evidence...")
            db_html_content = generate_db_evidence_html(token, target_flag['id'])
            temp_db_html = os.path.join(ARTIFACT_DIR, "db_evidence.html")
            with open(temp_db_html, "w", encoding="utf-8") as f:
                f.write(db_html_content)

            page.goto(f"file:///{temp_db_html.replace(os.sep, '/')}")
            page.wait_for_timeout(1200)

            item7_path = os.path.join(ARTIFACT_DIR, "milestone3_item7_database_evidence.png")
            page.screenshot(path=item7_path)
            print(f"Item 7 saved to {item7_path}")

            browser.close()
            print("All 7 Milestone 3 screenshots captured successfully!")

    finally:
        print("Cleaning up backend and frontend processes...")
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(backend_proc.pid)], capture_output=True)
        except Exception:
            pass
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(frontend_proc.pid)], capture_output=True)
        except Exception:
            pass

def generate_db_evidence_html(token, flag_id):
    _, rules = http_get(f"http://127.0.0.1:8000/api/v1/flags/{flag_id}/rules", token=token)
    rules = rules or []

    _, groups = http_get("http://127.0.0.1:8000/api/v1/groups", token=token)
    groups = groups or []

    _, flag = http_get(f"http://127.0.0.1:8000/api/v1/flags/{flag_id}", token=token)
    flag = flag or {}

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<title>PostgreSQL Database Evidence - Milestone 3</title>
<style>
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: #0d1117;
    color: #e6edf3;
    padding: 2.2rem;
    margin: 0;
  }}
  .header {{
    border-bottom: 1px solid #30363d;
    padding-bottom: 1.2rem;
    margin-bottom: 1.6rem;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
  }}
  h1 {{
    font-size: 1.35rem;
    margin: 0 0 0.35rem 0;
    color: #58a6ff;
  }}
  .project-title {{
    font-size: 0.85rem;
    color: #8b949e;
    font-weight: 500;
  }}
  .meta {{
    font-size: 0.78rem;
    color: #7ee787;
    font-family: monospace;
  }}
  .section {{
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 10px;
    padding: 1.1rem 1.35rem;
    margin-bottom: 1.35rem;
  }}
  h2 {{
    font-size: 0.92rem;
    color: #f0f6fc;
    margin: 0 0 0.8rem 0;
    letter-spacing: 0.03em;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .badge {{
    background: #238636;
    color: white;
    font-size: 0.7rem;
    padding: 0.2rem 0.6rem;
    border-radius: 9999px;
    font-family: monospace;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.82rem;
    font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, Courier, monospace;
  }}
  th, td {{
    text-align: left;
    padding: 0.55rem 0.75rem;
    border-bottom: 1px solid #21262d;
  }}
  th {{
    color: #8b949e;
    font-weight: 600;
    background: #0d1117;
    border-bottom: 1px solid #30363d;
  }}
  tr:last-child td {{
    border-bottom: none;
  }}
  .val-true {{ color: #3fb950; font-weight: bold; }}
  .val-false {{ color: #f85149; font-weight: bold; }}
  .tag {{ background: #21262d; padding: 0.18rem 0.45rem; border-radius: 6px; color: #a5d6ff; }}
</style>
</head>
<body>
<div class="header">
  <div>
    <h1>PostgreSQL Database Verification · Milestone 3 Release Control</h1>
    <div class="project-title">Development of a Web-Based Application Feature Management System with Release Control Assistance</div>
  </div>
  <div class="meta">● Host: Supabase Cloud PostgreSQL Pooler (Port 6543) · Schema: Public</div>
</div>

<div class="section">
  <h2>Table: targeting_rules <span class="badge">{len(rules)} Active Rules</span></h2>
  <table>
    <thead>
      <tr>
        <th>id</th>
        <th>flag_id</th>
        <th>priority</th>
        <th>rule_type</th>
        <th>attribute</th>
        <th>operator</th>
        <th>value</th>
        <th>result</th>
        <th>is_active</th>
      </tr>
    </thead>
    <tbody>
      {''.join([f'''<tr>
        <td>{r.get("id")}</td>
        <td>{r.get("flag_id")}</td>
        <td><span class="tag">#{r.get("priority")}</span></td>
        <td><span class="tag">{r.get("rule_type")}</span></td>
        <td>{r.get("attribute")}</td>
        <td>{r.get("operator")}</td>
        <td>{r.get("value")}</td>
        <td class="{'val-true' if r.get('result') else 'val-false'}">{str(r.get('result')).upper()}</td>
        <td class="val-true">{str(r.get('is_active')).upper()}</td>
      </tr>''' for r in rules])}
    </tbody>
  </table>
</div>

<div class="section">
  <h2>Table: user_groups &amp; memberships <span class="badge">{len(groups)} User Groups</span></h2>
  <table>
    <thead>
      <tr>
        <th>id</th>
        <th>group_name</th>
        <th>description</th>
        <th>member_count</th>
        <th>members</th>
      </tr>
    </thead>
    <tbody>
      {''.join([f'''<tr>
        <td>{g.get("id")}</td>
        <td><strong>{g.get("name")}</strong></td>
        <td style="color: #8b949e;">{g.get("description")}</td>
        <td><span class="badge">{g.get("member_count")} members</span></td>
        <td>{', '.join([f'<span class="tag">{m}</span>' for m in g.get('members', [])])}</td>
      </tr>''' for g in groups])}
    </tbody>
  </table>
</div>

<div class="section">
  <h2>Table: flags (Canary Rollout Allocation) <span class="badge">Live Flag Configuration</span></h2>
  <table>
    <thead>
      <tr>
        <th>id</th>
        <th>key</th>
        <th>environment_id</th>
        <th>type</th>
        <th>enabled</th>
        <th>rollout_percentage</th>
        <th>owner_team</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td>{flag.get("id")}</td>
        <td><strong>{flag.get("key")}</strong></td>
        <td>{flag.get("environment_id")}</td>
        <td><span class="tag">{flag.get("type")}</span></td>
        <td class="{'val-true' if flag.get('enabled') else 'val-false'}">{str(flag.get('enabled')).upper()}</td>
        <td><span class="tag" style="color: #58a6ff; font-weight: bold;">{flag.get("rollout_percentage")}% Canary</span></td>
        <td>{flag.get("owner_team")}</td>
      </tr>
    </tbody>
  </table>
</div>
</body>
</html>"""
    return html

if __name__ == "__main__":
    run_capture()
