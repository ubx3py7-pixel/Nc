import argparse, json, os, time, random, re, asyncio
from playwright.async_api import async_playwright

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True)
    parser.add_argument("--thread-url", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--storage-state", required=True)
    parser.add_argument("--headless", default="true")
    args = parser.parse_args()

    headless = args.headless.lower() == "true"
    names = [n.strip() for n in re.split(r"[,\n]", args.names) if n.strip()]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)

        context = await browser.new_context(
            storage_state=args.storage_state,
            viewport={"width": 412, "height": 915},
            is_mobile=True
        )

        page = await context.new_page()
        await page.goto(args.thread_url, timeout=60000)

        i = 0
        while True:
            name = names[i % len(names)]
            i += 1

            try:
                await page.locator('div[aria-label="Change group name"]').click()
                inp = page.locator('input[aria-label="Group name"]')
                await inp.fill(name)
                await page.locator('div:has-text("Save")').click()
                print(f"Renamed to {name}")
            except:
                print("Retrying...")
            await asyncio.sleep(3)

asyncio.run(main())