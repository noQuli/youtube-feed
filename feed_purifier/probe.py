import asyncio

import zendriver as zd


async def main():
    browser = await zd.start(user_data_dir="./yt_zendriver")
    page = await browser.get("https://youtube.com")
    await browser.wait(423213)


if __name__ == "__main__":
    asyncio.run(main())