"""Capture UI screenshots and basic browser audits with Playwright + local Chrome."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def find_chrome() -> str:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise SystemExit("找不到 Chrome/Edge，请设置环境变量 CHROME_PATH")


def audit(page, name: str) -> None:
    overflow = page.evaluate(
        "() => ({w: document.documentElement.scrollWidth, vw: window.innerWidth, "
        "h: document.documentElement.scrollHeight})"
    )
    print(f"audit {name}: scrollWidth={overflow['w']} viewport={overflow['vw']} height={overflow['h']}")
    if overflow["w"] > overflow["vw"] + 2:
        print(f"  WARNING: horizontal overflow on {name}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8010")
    parser.add_argument("--token", default="")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    seed = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
    out = ROOT / "screenshots"
    out.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=find_chrome(),
            headless=not args.headed,
        )
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
        page = context.new_page()
        if args.token:
            page.add_init_script(
                f"localStorage.setItem('agent-token', {json.dumps(args.token)})"
            )
        page.on("console", lambda message: errors.append(f"console {message.type}: {message.text}") if message.type == "error" else None)
        page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))

        page.goto(f"{base}/#/chat", wait_until="networkidle")
        page.wait_for_selector("#chat-messages")
        page.wait_for_function("() => document.querySelector('#chat-agent-name')?.textContent.length > 0")
        page.screenshot(path=str(out / "01-chat.png"))
        audit(page, "chat-desktop")

        page.goto(f"{base}/#/task/{seed['ppt']}", wait_until="networkidle")
        page.wait_for_selector(".task-title")
        page.wait_for_selector(".artifact-card")
        page.screenshot(path=str(out / "02-task-ppt.png"))
        audit(page, "task-ppt-desktop")

        page.click('#task-tabs [data-tab="reviews"]')
        page.wait_for_selector(".review-card")
        page.screenshot(path=str(out / "03-task-reviews.png"))

        page.click('#task-tabs [data-tab="blackboard"]')
        page.wait_for_selector(".bb-entry")
        page.screenshot(path=str(out / "04-task-blackboard.png"))

        page.goto(f"{base}/#/skills", wait_until="networkidle")
        page.wait_for_selector(".skill-card")
        page.screenshot(path=str(out / "05-skills.png"))
        audit(page, "skills-desktop")

        page.goto(f"{base}/#/knowledge", wait_until="networkidle")
        page.wait_for_selector(".doc-row")
        page.screenshot(path=str(out / "06-knowledge.png"))
        audit(page, "knowledge-desktop")

        page.goto(f"{base}/#/usage", wait_until="networkidle")
        page.wait_for_selector(".stat-card")
        page.screenshot(path=str(out / "07-usage.png"))
        audit(page, "usage-desktop")

        page.goto(f"{base}/#/team", wait_until="networkidle")
        page.wait_for_selector("#team-list")
        page.screenshot(path=str(out / "14-team.png"))
        audit(page, "team-desktop")

        page.goto(f"{base}/#/scenes", wait_until="networkidle")
        page.wait_for_selector("#scenes-list")
        page.screenshot(path=str(out / "18-scenes.png"))
        audit(page, "scenes-desktop")

        page.goto(f"{base}/#/canvas", wait_until="networkidle")
        page.wait_for_selector("#canvas-grid .canvas-widget")
        page.screenshot(path=str(out / "19-canvas.png"))
        audit(page, "canvas-desktop")

        page.goto(f"{base}/#/settings", wait_until="networkidle")
        page.wait_for_function("() => document.querySelector('#settings-agent-name')?.value.length > 0")
        page.screenshot(path=str(out / "20-settings.png"), full_page=True)
        audit(page, "settings-desktop")

        page.goto(f"{base}/#/task/{seed['ppt']}", wait_until="networkidle")
        page.wait_for_selector("#task-feedback-panel")
        page.locator("#task-feedback-panel").scroll_into_view_if_needed()
        page.screenshot(path=str(out / "17-task-feedback.png"))
        audit(page, "task-feedback")

        page.goto(f"{base}/#/tasks", wait_until="networkidle")
        page.wait_for_selector(".task-row")
        page.screenshot(path=str(out / "08-tasks.png"))
        audit(page, "tasks-desktop")

        mobile = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
        mobile_page = mobile.new_page()
        if args.token:
            mobile_page.add_init_script(
                f"localStorage.setItem('agent-token', {json.dumps(args.token)})"
            )
        mobile_page.on("console", lambda message: errors.append(f"mobile console {message.type}: {message.text}") if message.type == "error" else None)
        mobile_page.on("pageerror", lambda error: errors.append(f"mobile pageerror: {error}"))
        mobile_page.goto(f"{base}/#/chat", wait_until="networkidle")
        mobile_page.wait_for_selector("#chat-messages")
        mobile_page.screenshot(path=str(out / "09-chat-mobile.png"))
        audit(mobile_page, "chat-mobile")
        mobile_page.goto(f"{base}/#/task/{seed['ppt']}", wait_until="networkidle")
        mobile_page.wait_for_selector(".task-title")
        mobile_page.wait_for_selector(".artifact-card")
        mobile_page.screenshot(path=str(out / "10-task-mobile.png"), full_page=True)
        audit(mobile_page, "task-mobile")

        dark = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
        dark.add_init_script("localStorage.setItem('agent-theme','dark')")
        dark_page = dark.new_page()
        if args.token:
            dark_page.add_init_script(
                f"localStorage.setItem('agent-token', {json.dumps(args.token)})"
            )
        dark_page.on("console", lambda message: errors.append(f"dark console {message.type}: {message.text}") if message.type == "error" else None)
        dark_page.on("pageerror", lambda error: errors.append(f"dark pageerror: {error}"))
        dark_page.goto(f"{base}/#/chat", wait_until="networkidle")
        dark_page.wait_for_selector("#chat-messages")
        dark_page.wait_for_function("() => document.querySelector('#chat-agent-name')?.textContent.length > 0")
        dark_page.screenshot(path=str(out / "12-chat-dark.png"))
        audit(dark_page, "chat-dark")
        dark_page.goto(f"{base}/#/task/{seed['ppt']}", wait_until="networkidle")
        dark_page.wait_for_selector(".artifact-card")
        dark_page.screenshot(path=str(out / "13-task-dark.png"))
        audit(dark_page, "task-dark")

        browser.close()

    if errors:
        print("BROWSER ERRORS:")
        for item in errors:
            print(" -", item)
        sys.exit(1)
    print("screenshots written to", out)


if __name__ == "__main__":
    main()
