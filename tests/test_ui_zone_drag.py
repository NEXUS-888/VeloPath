"""Real-browser check of the strike zone box: moving, resizing, zoomed dragging, cancel. Skipped without Playwright + Chrome."""
import socket
import threading
import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

SETUP = """() => {
    document.getElementById('emptyState').classList.add('hidden');
    document.getElementById('viewStudioBtn').click();
    document.getElementById('videoZoneToggleBtn').click();
}"""


@pytest.fixture(scope="module")
def page():
    import uvicorn
    from velopath.server import app
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome")
        except sync_api.Error:
            server.should_exit = True
            pytest.skip("Chrome not installed")
        yield browser.new_page(viewport={"width": 1440, "height": 950}), f"http://127.0.0.1:{port}/"
        browser.close()
    server.should_exit = True


@pytest.fixture
def studio(page):
    pg, url = page
    pg.goto(url)
    pg.evaluate(SETUP)
    pg.locator("#interactiveZoneBox").wait_for()  # a busy computer needs longer than a fixed pause
    pg.wait_for_timeout(100)
    x, y, w, h = box(pg)
    drag(pg, x + w, y + h, 44 - w, 54 - h)  # a real strike zone is about this small on screen
    return pg


def box(pg):
    b = pg.locator("#interactiveZoneBox").bounding_box()
    return b["x"], b["y"], b["width"], b["height"]


def drag(pg, x, y, dx, dy):
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x + dx / 2, y + dy / 2)
    pg.mouse.move(x + dx, y + dy)
    pg.mouse.up()


def test_small_zone_moves_from_anywhere_inside_it(studio):
    for fx, fy in [(.5, .5), (.2, .2), (.8, .2), (.2, .8), (.8, .8)]:
        x, y, w, h = box(studio)
        drag(studio, x + w * fx, y + h * fy, 40, -20)
        assert box(studio) == pytest.approx((x + 40, y - 20, w, h), abs=1.5)
        drag(studio, x + 40 + w * fx, y - 20 + h * fy, -40, 20)


def test_corner_resize_keeps_the_opposite_corner_still(studio):
    x, y, w, h = box(studio)
    drag(studio, x + w + 3, y + h + 3, 30, 20)
    assert box(studio) == pytest.approx((x, y, w + 30, h + 20), abs=1.5)
    drag(studio, x - 3, y - 3, 10, 10)
    assert box(studio) == pytest.approx((x + 10, y + 10, w + 20, h + 10), abs=1.5)


def test_zone_follows_the_mouse_when_zoomed_and_never_pans_the_video(studio):
    studio.keyboard.press("x")
    studio.wait_for_timeout(400)
    stage = studio.locator("#videoStage").evaluate("e => e.style.transform")
    x, y, w, h = box(studio)
    drag(studio, x + w / 2, y + h / 2, 50, 25)
    assert box(studio) == pytest.approx((x + 50, y + 25, w, h), abs=2)
    assert studio.locator("#videoStage").evaluate("e => e.style.transform") == stage


def test_zone_stays_inside_the_video(studio):
    x, y, w, h = box(studio)
    v = studio.locator("#videoDropZone").bounding_box()
    drag(studio, x + w / 2, y + h / 2, -x, -y)
    x, y, *_ = box(studio)
    assert x >= v["x"] - 1 and y >= v["y"] - 1


def test_arrow_keys_nudge_and_escape_restores(studio):
    x, y, w, h = box(studio)
    studio.keyboard.press("Shift+ArrowRight")
    moved = box(studio)
    assert moved[0] > x and moved[1:] == pytest.approx((y, w, h), abs=.5)
    studio.keyboard.press("Escape")
    assert not studio.locator("#interactiveZoneBox").is_visible()
    studio.keyboard.press("z")
    assert box(studio)[2] > w  # back to the zone as it was before this calibration


def test_pages_fit_a_phone_and_load_nothing_from_the_internet(page):
    pg, url = page
    outside = []
    pg.on("request", lambda r: None if r.url.startswith((url, "blob:", "data:")) else outside.append(r.url))
    pg.set_viewport_size({"width": 390, "height": 844})
    try:
        pg.goto(url)
        for tab in ("viewOverviewBtn", "viewStudioBtn", "viewScoreBtn"):
            pg.click(f"#{tab}")
            assert pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, tab
    finally:
        pg.set_viewport_size({"width": 1440, "height": 950})
    assert outside == []
