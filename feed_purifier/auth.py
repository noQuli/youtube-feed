from __future__ import annotations

import asyncio
from pathlib import Path

import zendriver as zd


YOUTUBE_HOME = "https://www.youtube.com/"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROFILE_DIR = PROJECT_ROOT / "yt_zendriver"


def _resolve_cookie_path(auth_cookie_file: str) -> Path:
    raw_path = Path(auth_cookie_file).expanduser()
    if raw_path.is_absolute():
        return raw_path

    cwd_path = (Path.cwd() / raw_path).resolve()
    if cwd_path.exists():
        return cwd_path
    return (PROJECT_ROOT / raw_path).resolve()


def _resolve_extension_path(extension_path: str) -> Path:
    raw_path = Path(extension_path).expanduser()
    if raw_path.is_absolute():
        return raw_path
    return (PROJECT_ROOT / raw_path).resolve()


async def start_browser(
    headless: bool,
    browser_channel: str,
    use_ad_blocker: bool,
    ad_blocker_path: str,
) -> zd.Browser:
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    browser_args: list[str] = []

    if use_ad_blocker:
        extension_dir = _resolve_extension_path(ad_blocker_path)
        if extension_dir.exists() and extension_dir.is_dir():
            browser_args.append(f"--load-extension={extension_dir}")
            browser_args.append("--autoplay-policy=no-user-gesture-required")
            print(f"[INFO] Ad blocker enabled: {extension_dir}")
        else:
            print(
                f"[WARN] Ad blocker path not found: {extension_dir}. "
                "Starting browser without ad blocker extension."
            )

    try:
        return await zd.start(
            headless=headless,
            browser_channel=browser_channel,
            user_data_dir=str(PROFILE_DIR),
            browser_args=browser_args,
        )
    except Exception as exc:
        raise RuntimeError(
            f"Failed to start browser with channel '{browser_channel}'."
        ) from exc


async def _is_logged_in(tab: zd.Tab) -> bool:
    status_script = """
    (() => {
      const avatarSelectors = [
        'button#avatar-btn',
        'button[aria-label*="Google Account" i]',
        'ytd-topbar-menu-button-renderer #avatar-btn'
      ];

      const signInSelectors = [
        'a[href*="ServiceLogin"]',
        'ytd-button-renderer a[href*="ServiceLogin"]',
        'yt-button-view-model a[href*="ServiceLogin"]'
      ];

      const hasAvatar = avatarSelectors.some((selector) => document.querySelector(selector));
      const hasSignIn = signInSelectors.some((selector) => document.querySelector(selector));

      return { hasAvatar, hasSignIn };
    })()
    """

    for _ in range(3):
        await tab.sleep(1.5)
        try:
            status = await tab.evaluate(status_script)
        except Exception:
            continue

        if not isinstance(status, dict):
            continue

        if bool(status.get("hasAvatar")):
            print("✅ Success: Logged-in avatar detected")
            return True
        if bool(status.get("hasSignIn")):
            print("❌ Failed: Sign-in prompt detected")
            return False

    print("⚠️ Warning: Could not determine login status reliably.")
    return False


async def ensure_youtube_auth(
    browser: zd.Browser,
    auth_cookie_file: str,
    headless: bool,
    force_login: bool,
) -> zd.Tab:
    cookie_path = _resolve_cookie_path(auth_cookie_file)
    await browser.get(YOUTUBE_HOME)
    print(browser.tabs)
    await browser.tabs[1].close()
    tab = browser.tabs[0]
    await tab.get(YOUTUBE_HOME)
    if not force_login:
        if await _is_logged_in(tab):
            cookie_path.parent.mkdir(parents=True, exist_ok=True)
            await browser.cookies.save(file=str(cookie_path))
            return tab

        if cookie_path.exists():
            try:
                await browser.cookies.load(file=str(cookie_path))
                await tab.get(YOUTUBE_HOME)
                await tab.sleep(1.0)
            except Exception as exc:
                print(f"[WARN] Cookie load failed: {exc}")

        if await _is_logged_in(tab):
            cookie_path.parent.mkdir(parents=True, exist_ok=True)
            await browser.cookies.save(file=str(cookie_path))
            return tab

    if headless:
        raise RuntimeError(
            "No valid YouTube auth cookies found in headless mode. "
            "Run once without --headless to login and save cookies."
        )

    print("\nLogin required: complete YouTube login in the opened browser window.")
    await asyncio.to_thread(input, "Press Enter after login is complete...")

    await tab.get(YOUTUBE_HOME)
    await tab.sleep(1.0)

    if not await _is_logged_in(tab):
        raise RuntimeError("YouTube login was not detected. Please retry.")

    cookie_path.parent.mkdir(parents=True, exist_ok=True)
    await browser.cookies.save(file=str(cookie_path))
    print(f"Saved auth cookies to: {cookie_path}")

    return tab
