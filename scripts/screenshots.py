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
    ("dashboard", "/"),
    ("carte", "/map"),
    ("alertes", "/alerts"),
    ("labo-ml", "/lab"),
    ("simulateur-3d", "/simulator"),
    ("biodiversite", "/biodiversity"),
    ("assistant", "/assistant"),
    ("rapports", "/reports"),
    ("demo", "/demo"),
]

# sélecteurs à attendre avant capture (preuve que la page est peuplée)
WAIT_FOR = {
    "/map": ".maplibregl-canvas",
    "/simulator": "canvas",
    "/lab": "table, canvas, svg",
}

# scroll vertical avant capture (px) — pour montrer les sections basses
SCROLL_Y = {
    "/lab": 700,      # descendre sous le tableau FWI vers les modèles
    "/alerts": 300,
}


def shot(page, name):
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
    print("captured", name)


def main():
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="msedge")
        except Exception:
            browser = p.chromium.launch()
        ctx = browser.new_context(
            viewport={"width": 1680, "height": 1000},
            device_scale_factor=2,  # rendu net pour impression PDF
        )
        page = ctx.new_page()

        # ---- login ----
        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.wait_for_timeout(1200)
        shot(page, "01-login")

        page.fill('input[type="email"], input[name="email"]', "admin@forest.local")
        page.fill('input[type="password"]', "Admin2026!")
        page.click('button[type="submit"], button:has-text("Connect")')
        page.wait_for_url("**/", timeout=20000)
        page.wait_for_timeout(3000)

        for name, route in PAGES:
            page.goto(f"{BASE}{route}", wait_until="networkidle")
            sel = WAIT_FOR.get(route)
            if sel:
                try:
                    page.wait_for_selector(sel, timeout=15000)
                except Exception:
                    pass
            # laisse charts (animations) + tuiles carte se stabiliser
            page.wait_for_timeout(11000 if route in ("/map", "/simulator") else 4000)

            # scroll éventuel pour cadrer la section utile
            sy = SCROLL_Y.get(route)
            if sy:
                page.mouse.wheel(0, sy)
                page.wait_for_timeout(1500)

            # assistant : poser une vraie question pour montrer une réponse
            if route == "/assistant":
                try:
                    inp = page.locator('input[placeholder*="Posez"], input[placeholder*="question"]').first
                    inp.fill("Quel est le risque incendie actuel sur la parcelle ?")
                    page.locator('button:has-text("Envoyer"), button:has-text("Send")').first.click()
                    page.wait_for_timeout(12000)  # réponse LLM ou mode dégradé
                except Exception as e:
                    print("assistant interaction failed:", e)

            shot(page, name)

        browser.close()


if __name__ == "__main__":
    main()
