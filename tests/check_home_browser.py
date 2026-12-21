"""Exercise the built home and directory with Playwright. No real feedback is read or sent."""
import argparse
import hashlib
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def scroll_to(page, selector):
    page.locator(selector).evaluate("el => el.scrollIntoView({block:'center',behavior:'instant'})")


def check_motion(page, mobile):
    page.evaluate("""() => {
        window.heartWrites = 0;
        new MutationObserver(() => window.heartWrites++).observe(
            document.getElementById('heart'), {attributes: true, attributeFilter:['style']});
    }""")
    scroll_to(page, "#work-naimahjong")
    page.wait_for_timeout(1550)
    assert page.evaluate("heartWrites > 0")
    page.evaluate("heartWrites = 0")
    page.wait_for_timeout(200)
    assert page.evaluate("heartWrites === 0"), "Resting heart still receiving style updates"
    assert page.locator(".hand.out-of-view").count() == 2
    assert page.locator("#heart.in-transit").count() == 1
    assert page.evaluate("""() => !document.getAnimations().some(a =>
        a.playState === 'running' && a.animationName === 'boil' &&
        a.effect.target.closest('.tile:not(.is-lit), .hand, #heart .rays'))""")
    if not mobile:
        page.locator("#work-naimahjong").hover()
    page.wait_for_function("""() => {
        const tile = document.querySelector('.tile.is-lit');
        return tile && tile.querySelector('.tile-float').getAnimations().some(
            a => a.animationName === 'pen-float' && a.playState === 'running') &&
            tile.querySelectorAll('.tile-pen .boil > *').length === 3;
    }""")
    page.evaluate("window.scrollTo({top:document.body.scrollHeight,behavior:'instant'})")
    page.wait_for_selector(".spark", state="attached", timeout=3000)
    assert page.evaluate("""() => {
        const slot = document.querySelector('#heart-to').getBoundingClientRect();
        const heart = document.querySelector('#heart').getBoundingClientRect();
        return Math.abs(slot.x + slot.width / 2 - heart.x - heart.width / 2) < 10 &&
               Math.abs(slot.y + slot.height / 2 - heart.y - heart.height / 2) < 18;
    }""")
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_selector("html.route-still")
    assert page.locator(".spark").count() == 0 and not page.locator("#heart").is_visible()
    assert page.evaluate("""() => [...document.querySelectorAll('.hand .rest-heart')].every(heart =>
        getComputedStyle(heart).display !== 'none' &&
        [...heart.querySelectorAll('.boil > *')].map(e => getComputedStyle(e).opacity).join() === '1,0,0')""")
    page.emulate_media(reduced_motion="no-preference")
    page.wait_for_selector("html.route-on")
    scroll_to(page, ".mast")
    page.wait_for_selector(".hand--give:not(.out-of-view)")
    assert page.evaluate("""() => [...document.querySelectorAll('.rest-heart')].every(
        e => getComputedStyle(e).display === 'none')""")
    page.locator(".mast .fb-open").click()
    page.wait_for_selector("#feedback[open]")
    page.keyboard.press("Escape")
    page.wait_for_selector("#feedback[open]", state="detached")
    if mobile:
        viewport = page.viewport_size
        landscape = {"width": viewport["height"], "height": viewport["width"]}
        for size in (landscape, viewport):
            page.set_viewport_size(size)
            page.wait_for_function("""() => {
                const svg = document.querySelector('#route').viewBox.baseVal;
                return svg.width === document.documentElement.clientWidth &&
                       svg.height === document.body.offsetHeight &&
                       document.documentElement.scrollHeight <= document.body.offsetHeight + 1;
            }""")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_page(page, origin, route, mobile):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None)
    page.route("**/__syl/feedback*", lambda req: req.fulfill(json={"messages": [], "total": 0, "more": False}))
    response = page.goto(origin + route, wait_until="load")
    assert response.status == 200
    disk = ROOT / route.lstrip("/") / "index.html"
    assert hashlib.sha256(response.body()).digest() == hashlib.sha256(disk.read_bytes()).digest()
    page.evaluate("document.fonts.ready")
    assert page.evaluate("() => [...document.fonts].every(f => f.status !== 'error')")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("""() => [...document.querySelectorAll('.tile')].every(t => {
        const b = t.getBoundingClientRect();
        return b.x >= -1 && b.right <= innerWidth + 1 && b.height >= 44;
    })""")
    icons = page.evaluate("""async () => {
        const icons = [...document.querySelectorAll('img.tile-icon')];
        for (const img of icons) img.loading = 'eager';
        await Promise.all(icons.map(img => img.decode()));
        return icons.map(img => {
            const width = img.srcset.split(',').find(s => new URL(s.trim().split(' ')[0], location).href === img.currentSrc);
            return [parseInt(width.trim().split(' ')[1]), img.clientWidth * devicePixelRatio];
        });
    }""")
    assert len(icons) == page.locator(".tile").count() > 0
    assert all(width >= min(320, drawn) for width, drawn in icons)
    if route == "/":
        check_motion(page, mobile)
    else:
        assert page.locator("#syl-home-shortcut").count() == 1
        assert page.locator(".portfolio-link:not([data-project])").count() == 0
        page.locator('.chips a[href="#portfolio-games"]').click()
        page.wait_for_url("**/#portfolio-games")
        page.wait_for_selector(".mascot.out-of-view", state="attached")
        assert page.evaluate("""() => !document.getAnimations().some(a =>
            a.playState === 'running' && a.effect.target.closest('.mascot .boil'))""")
        scroll_to(page, ".mascot")
        page.wait_for_selector(".mascot:not(.out-of-view)")
        page.locator(".mascot").click()
        page.wait_for_selector(".mascot.is-spun", state="attached")
        page.wait_for_selector(".mascot.is-spun", state="detached")
    assert not errors, errors
    return sorted(set(width for width, _ in icons))


def run(origin, executable_path=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=executable_path)
        try:
            for width, height, scale in [(1440, 900, 1), (390, 844, 3), (320, 720, 2)]:
                mobile = width < 700
                context = browser.new_context(viewport={"width": width, "height": height},
                                              device_scale_factor=scale, is_mobile=mobile, has_touch=mobile,
                                              locale="zh-CN", user_agent="ShouYuLove-QA")
                try:
                    for route in ("/", "/portfolio/"):
                        page = context.new_page()
                        page.set_default_timeout(6000)
                        sizes = check_page(page, origin.rstrip("/"), route, mobile)
                        print(route, width, "DPR", scale, "icon widths", sizes, flush=True)
                        page.close()
                finally:
                    context.close()
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8040")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    run(args.origin, args.chromium)
