"""Actual Chromium CI workflow; local UI inspection uses a browser separately."""

import asyncio
import json
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runtime/browser"
TEST_ID = "553082bb3734610024bb0000"


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    log = (OUT / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            "run.py",
            "--port",
            str(port),
            "--database",
            str(OUT / "archive.db"),
        ],
        cwd=ROOT,
        stdout=log,
        stderr=log,
    )
    checks, errors = [], []
    status, failure = "failed", None
    try:
        for _ in range(180):
            if process.poll() is not None:
                raise RuntimeError("Owned preview exited")
            try:
                with urllib.request.urlopen(
                    base + "/api/archive", timeout=1
                ) as response:
                    metadata = json.load(response)
                break
            except OSError:
                await asyncio.sleep(1)
        else:
            raise RuntimeError("Preview startup timed out")
        assert metadata["totals"]["arms"] == 150817
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            context = await browser.new_context(
                viewport={"width": 1440, "height": 1000},
                accept_downloads=True,
            )
            page = await context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.goto(base)
            await expect(page.locator(".experiment-item")).to_have_count(40)
            await page.evaluate("document.fonts.ready")
            assert await page.evaluate(
                "document.fonts.check('16px Asap') && document.fonts.check('700 30px Passion')"
            )
            checks.append("real archive and locally bundled fonts loaded")
            await page.locator("#search").fill("climate")
            await expect(page.locator("#list-count")).to_have_text("233 tests")
            await page.locator(f'.experiment-item[data-id="{TEST_ID}"]').click()
            await expect(page.locator("#selected-title")).to_have_text(
                "E beat A"
            )
            await expect(page.locator(".forest-row")).to_have_count(6)
            await expect(page.locator(".arm-values strong").first).to_have_text("0.15%")
            checks.append(
                "actual climate experiment: six source packages and measured rate"
            )
            await page.screenshot(path=str(OUT / "real-packages.png"))
            async with page.expect_download() as event:
                await page.locator("#export").click()
            download = await event.value
            await download.save_as(OUT / "analysis.json")
            exported = json.loads((OUT / "analysis.json").read_text(encoding="utf-8"))
            response = await context.request.get(
                base + f"/api/archive/experiments/{TEST_ID}"
            )
            assert exported == await response.json()
            assert (
                exported["input_sha256"]
                == "f4a65d25a084f940680a3325935d460d31b91f220da832c7cefd6f2c8d2b637b"
            )
            checks.append("actual download has exact source-bound API parity")
            await page.locator("#contrasts-tab").click()
            await expect(page.locator(".forest-row")).to_have_count(5)
            await expect(page.locator(".arm-values strong").first).to_have_text(
                "+0.34 in 100"
            )
            assert "allowing for every comparison" in await page.locator(
                ".interval-svg"
            ).first.get_attribute("aria-label")
            checks.append(
                "contrasts and accessible human-unit bounds match actual result"
            )
            await page.screenshot(path=str(OUT / "real-differences.png"))
            await page.locator("#options-open").click()
            await expect(page.locator("#options")).to_be_visible()
            assert (
                await page.evaluate("getComputedStyle(document.body).overflow")
                == "hidden"
            )
            await page.locator("#question").fill(
                "Did a different picture help this climate story?"
            )
            await page.locator("#save-plan").click()
            await expect(page.locator("#plan-status")).to_have_text("Saved, version 1")
            await page.locator("#alpha").select_option("0.01")
            await expect(page.locator("#save-plan")).to_be_enabled()
            await page.locator("#freeze-plan").click()
            await expect(page.locator("#notice")).to_have_text(
                "Save your changes before locking."
            )
            checks.append(
                "unsaved options cannot silently freeze the preceding version"
            )
            await page.locator("#save-plan").click()
            await expect(page.locator("#plan-status")).to_have_text("Saved, version 2")
            await page.locator("#freeze-plan").click()
            await expect(page.locator("#plan-status")).to_have_text(
                "Locked, version 3"
            )
            await expect(page.locator("#alpha")).to_be_disabled()
            async with page.expect_download() as event:
                await page.locator("#plan-export").click()
            await (await event.value).save_as(OUT / "frozen.json")
            frozen = json.loads((OUT / "frozen.json").read_text(encoding="utf-8"))
            assert len(frozen["specification"]["history"]) == 3
            assert frozen["analysis"]["alpha"] == 0.01
            assert (
                frozen["specification"]["payload"]["method_binding"]
                == frozen["analysis"]["method_binding"]
            )
            checks.append("revision history and immutable source/method-bound export")
            await page.screenshot(path=str(OUT / "frozen-specification.png"))
            await page.reload()
            await expect(page.locator(".experiment-item")).to_have_count(40)
            await page.locator("#options-open").click()
            await page.get_by_text("Saved before", exact=True).click()
            await page.locator(".saved-plan").first.click()
            await expect(page.locator("#plan-status")).to_have_text(
                "Locked, version 3"
            )
            await expect(page.locator("#selected-title")).to_have_text(
                "Too close to call"
            )
            await page.get_by_role("button", name="Close", exact=True).click()
            checks.append("frozen specification survives real browser reload")
            await page.locator("#quality-open").click()
            await expect(page.locator("#quality-content")).to_contain_text("7,019")
            await page.screenshot(path=str(OUT / "archive-quality.png"))
            await page.get_by_role("button", name="Close this list").click()
            await page.locator("#quality").select_option("notice")
            await expect(page.locator("#exclusion")).to_be_visible()
            await page.locator("#contrasts-tab").click()
            await expect(page.locator("#forest")).to_have_text(
                "This test doesn’t get a winner."
            )
            checks.append(
                "publisher-warning records retain source counts but withhold outcome comparisons"
            )
            await page.set_viewport_size({"width": 390, "height": 844})
            assert await page.evaluate(
                "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
            ), await page.evaluate(
                "[...document.querySelectorAll('*')].filter(e=>e.getBoundingClientRect().right>innerWidth).map(e=>[e.tagName,e.id,e.className,e.getBoundingClientRect().right]).slice(0,20)"
            )
            await page.screenshot(path=str(OUT / "mobile.png"))
            await page.locator("#options-open").click()
            assert await page.evaluate(
                "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
            )
            await page.get_by_role("button", name="Close", exact=True).click()
            checks.append("390px page and drawer have no horizontal overflow")

            # Controlled hostile text is labeled, isolated and never added to the publisher database.
            async def hostile(route):
                response = await route.fetch()
                data = await response.json()
                data["arms"][0][
                    "headline"
                ] = '<img src=x onerror="window.injected=true">'
                await route.fulfill(response=response, json=data)

            await page.route(f"**/api/archive/experiments/{TEST_ID}?*", hostile)
            await page.locator("#quality").select_option("eligible")
            await page.locator("#search").fill(TEST_ID)
            await expect(page.locator("#selected-title")).to_have_text(
                "E beat A"
            )
            await page.locator("#rates-tab").click()
            await expect(page.locator(".arm-label").first).to_have_text(
                '<img src=x onerror="window.injected=true">'
            )
            assert not await page.evaluate("Boolean(window.injected)")
            assert await page.locator("#forest img").count() == 0
            checks.append("controlled untrusted headline renders as literal text")
            await page.unroute(f"**/api/archive/experiments/{TEST_ID}?*", hostile)
            await page.goto(base + "/calculator")
            assert "Asap" in await page.evaluate(
                "getComputedStyle(document.body).fontFamily"
            )
            assert await page.locator("#experiment-form").count() == 1
            await page.locator("#experiment-form button").click()
            await expect(page.locator("#results h2").first).to_have_text(
                "Yes, it did better"
            )
            await expect(page.locator("#plan")).to_contain_text("people for each one")
            assert await page.evaluate(
                "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
            )
            await page.screenshot(path=str(OUT / "calculator.png"), full_page=True)
            checks.append("the calculator answers in words")
            assert not errors, errors
            await context.close()
            await browser.close()
        status = "passed"
    except Exception as error:
        failure = str(error)
        raise
    finally:
        (OUT / "workflow.json").write_text(
            json.dumps(
                {
                    "status": status,
                    "failure": failure,
                    "checks": checks,
                    "page_errors": errors,
                    "actual_source_experiment": TEST_ID,
                    "controlled_fixture": "One intercepted response with an HTML-looking headline; no source/database modification",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        log.close()


if __name__ == "__main__":
    asyncio.run(main())
