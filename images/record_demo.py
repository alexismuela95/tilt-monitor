"""Record the demo page as an animation for the README. It needs Microsoft Edge, Playwright and Pillow.

Usage: python images/record_demo.py      (writes images/demo.gif)
"""
import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    frames, times = [], []

    def photo(page, duration):
        frames.append(Image.open(io.BytesIO(page.screenshot())).convert("RGB").resize((900, 884), Image.LANCZOS))
        times.append(duration)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1140, "height": 1120})
        page.goto((ROOT / "demo" / "index.html").as_uri())
        area = page.locator("#scene").bounding_box()
        x, y = area["x"] + area["width"] / 2, area["y"] + area["height"] / 3
        page.mouse.move(x, y)
        page.mouse.down()
        page.wait_for_timeout(300)
        for i in range(24):  # tilt the sensor little by little until the alert
            page.mouse.move(x + 3.4 * i, y - 1.1 * i)
            page.wait_for_timeout(180)
            photo(page, 170)
        page.mouse.up()
        for _ in range(5):
            page.wait_for_timeout(500)
            photo(page, 400)
        page.click("#change")
        page.wait_for_timeout(200)
        photo(page, 2600)
        page.click("#repeat")
        page.wait_for_timeout(200)
        photo(page, 2600)
        page.click("#block")
        for _ in range(4):
            page.wait_for_timeout(1000)
            photo(page, 600)
        times[-1] = 2600
        browser.close()
    palette = frames[-6].quantize(96)
    small = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    small[0].save(ROOT / "images" / "demo.gif", save_all=True, append_images=small[1:], duration=times, loop=0, optimize=True)


if __name__ == "__main__":
    main()
