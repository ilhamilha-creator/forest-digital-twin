"""Capture les écrans de l'app pour le dossier de soumission.

Usage: backend/.venv/Scripts/python scripts/screenshots.py
Nécessite playwright + chromium installés.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:5173"
OUT = Path(__file__).parent.parent / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("login", "/login", False),
    ("dashboard", "/", True),
    ("carte", "/map", True),
    ("alertes", "/alerts", True),
    ("labo-ml", "/lab", True),
    ("simulateur-3d", "/simulator", True),
    ("biodiversite", "/biodiversity", True),
    ("assistant", "/assistant", True),
    ("rapports", "/reports", True),
    ("demo", "/demo", True),
]


def main():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except Exception:
            browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1600, "height": 950}, device_scale_factor=1.5)
        page = ctx.new_page()

        # login
        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / "01-login.png"), full_page=False)

        page.fill('input[type="email"], input[name="email"]', "admin@forest.local")
        page.fill('input[type="password"]', "Admin2026!")
        page.click('button[type="submit"], button:has-text("Connect")')
        page.wait_for_url("**/", timeout=15000)
        page.wait_for_timeout(2500)

        for name, route, _ in PAGES[1:]:
            page.goto(f"{BASE}{route}", wait_until="networkidle")
            page.wait_for_timeout(2500)  # laisse les cartes/charts se charger
            safe = name.replace("/", "_")
            page.screenshot(path=str(OUT / f"{safe}.png"), full_page=False)
            print("captured", name)

        browser.close()


if __name__ == "__main__":
    main()
