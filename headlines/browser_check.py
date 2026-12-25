"""Plays the headline page on a desktop and a phone. FILM=file.webp also saves a short film of it."""

import io
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).parent / "index.html").resolve().as_uri()


def play(page, shot=lambda ms: None):
    shot(1500)
    for i in (1, 0, 1):
        page.locator("#" + "ab"[i]).click()
        shot(1700)
        page.locator("#next").click()
        shot(900)
    page.locator("#chart").scroll_into_view_if_needed()
    page.evaluate("scrollTo(0, document.querySelectorAll('section')[1].offsetTop)")
    shot(2600)
    page.evaluate("scrollTo(0, document.querySelectorAll('section')[2].offsetTop)")
    shot(2600)
    page.locator("#mine").fill("5 of these are free")
    shot(1800)


def main():
    film = os.environ.get("FILM")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in ((1280, 900), (390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(PAGE)
            page.evaluate("document.fonts.ready")
            frames = []

            def shot(ms):
                if film and width == 1280:
                    frames.append((page.screenshot(), ms))

            play(page, shot)
            assert "for 3." in page.locator("#say").inner_text() or "out of 3" in page.locator("#say").inner_text()
            assert page.locator("#found li").count() == 2
            assert page.locator("#chart .bar").count() == 10
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            for b in page.locator(".track b").all():
                box = b.bounding_box()
                assert box["x"] >= 0 and box["x"] + box["width"] <= width, b.inner_text()
            assert not errors, errors
            if frames:
                from PIL import Image

                images = [Image.open(io.BytesIO(f)).convert("RGB").resize((960, 675), Image.LANCZOS) for f, _ in frames]
                images[0].save(film, save_all=True, append_images=images[1:], duration=[ms for _, ms in frames], loop=0, quality=80, method=6)
            page.close()
        browser.close()
    print("headline page works on a desktop and a phone")


if __name__ == "__main__":
    main()
