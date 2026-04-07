from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

from .auth import ensure_youtube_auth, start_browser
from .classifier import BaseClassifier
from .types import VideoCandidate


async def _sleep(seconds: float) -> None:
    await asyncio.sleep(max(0.0, seconds))


def _normalize_url(raw_url: str) -> str:
    if raw_url.startswith("http://") or raw_url.startswith("https://"):
        return raw_url
    return f"https://www.youtube.com{raw_url}"


async def _extract_candidates(tab: Any, max_videos: int) -> list[VideoCandidate]:
    script = f"""
(() => {{
    const seenUrls = new Set();
    const items = [];

    const titleLinks = [...document.querySelectorAll('a[href*="/watch?v="]')].filter(a => {{
        const cls = a.className || '';
        return (
            !cls.includes('content-image') &&
            !cls.includes('yt-spec-button') &&
            !cls.includes('thumbnail')
        );
    }});

    for (const titleLink of [...new Set(titleLinks)]) {{
        const rawHref = titleLink.getAttribute('href') || '';
        if (!rawHref.includes('/watch?v=')) continue;

        const absoluteUrl = rawHref.startsWith('http')
            ? rawHref
            : 'https://www.youtube.com' + rawHref;

        if (seenUrls.has(absoluteUrl)) continue;

        // aria-label excluded — it contains duration suffix on YouTube
        const title = (
            titleLink.querySelector('span[role="text"]')?.textContent
            || titleLink.getAttribute('title')
            || titleLink.textContent
            || ''
        ).trim();

        if (!title || /^[\d:]+$/.test(title)) continue;

        const card = titleLink.closest('[class*="lockup"], ytd-rich-item-renderer, ytd-video-renderer');
        const channelLink = card?.querySelector('a[href*="/@"], a[href*="/channel/"], a[href*="/user/"]');
        const channel = (channelLink?.textContent || 'Unknown').trim();

        items.push({{ title, channel, url: absoluteUrl }});
        seenUrls.add(absoluteUrl);

        if (items.length >= {max_videos}) break;
    }}

    return items;
}})()
"""
    raw_items = await tab.evaluate(script)
    print(raw_items)
    if not isinstance(raw_items, list):
        return []

    items: list[VideoCandidate] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue

        title = str(item.get("title", "")).strip()
        channel = str(item.get("channel", "Unknown")).strip() or "Unknown"
        url = str(item.get("url", "")).strip()
        if not title or not url:
            continue

        items.append(
            VideoCandidate(title=title, channel=channel, url=_normalize_url(url))
        )

    return items


async def _hide_video_as_not_interested(
    tab: Any, video_url: str, execute: bool
) -> None:
    if not execute:
        print("  [DRY] Would click menu and select 'Not interested'")
        return

    script = f"""
(() => {{
    const targetUrl = {json.dumps(video_url)};

    const titleLinks = [...document.querySelectorAll('a[href*="/watch?v="]')].filter(a => {{
        const cls = a.className || '';
        return !cls.includes('content-image') && !cls.includes('yt-spec-button') && !cls.includes('thumbnail');
    }});

    const titleLink = titleLinks.find(a => {{
        const href = a.getAttribute('href') || '';
        const abs = href.startsWith('http') ? href : 'https://www.youtube.com' + href;
        return abs === targetUrl;
    }});

    if (!titleLink) return 'CARD_NOT_FOUND';

    const card = titleLink.closest('[class*="lockup"], ytd-rich-item-renderer, ytd-video-renderer');
    if (!card) return 'CARD_NOT_FOUND';

    // aria-label is stable — YouTube won't break their own accessibility
    const menu = card.querySelector('button[aria-label="More actions"]');
    if (!menu) return 'MENU_NOT_FOUND';

    const fill = menu.querySelector('yt-touch-feedback-shape div:last-child');
    if (!fill) return 'FILL_NOT_FOUND';

    fill.click();
    return 'MENU_CLICKED';
}})()
"""

    result = await tab.evaluate(script)
    if result != "MENU_CLICKED":
        print(f"  [WARN] Menu step failed: {result}")
        return

    await asyncio.sleep(1)

    not_interested_script = """
(() => {
    const items = [...document.querySelectorAll('yt-list-item-view-model')];
    const item = items.find(el => el.textContent.toLowerCase().includes('not interested'));
    const target = item?.querySelector('button > div > div');
    if (!target) return 'ITEM_NOT_FOUND: ' + items.map(el => el.textContent.trim()).join(' | ');
    target.click();
    return 'CLICKED';
})()
"""

    result2 = await tab.evaluate(not_interested_script)
    if result2 != "CLICKED":
        print(f"  [WARN] 'Not interested' click failed: {result2}")
    else:
        print(f"  [OK] Marked as not interested: {video_url}")

async def _finish_watch_and_close(video_tab: Any, watch_seconds: int) -> None:
    try:
        # Watch the video for the required duration in the background
        await asyncio.sleep(float(max(1, watch_seconds)))
    finally:
        # Close the tab safely when the timer ends
        with contextlib.suppress(Exception):
            await video_tab.close()

async def _watch_and_like(
    browser: Any, url: str, watch_seconds: int, execute: bool
) -> None:
    if not execute:
        print(f"  [DRY] Would open video, watch {watch_seconds}s, and Like")
        return

    video_tab = await browser.get(url, new_tab=True)
    try:
        await _sleep(5.0)

        like_script = """
(() => {
    // Strategy 1: aria-pressed on button inside like-button-view-model (structure-based)
    const btn = document.querySelector('like-button-view-model button');
    if (btn) {
        if (btn.getAttribute('aria-pressed') === 'true') return 'ALREADY_LIKED';
        // Find the innermost div — the clickable fill, whatever it's called
        const divs = btn.querySelectorAll('div');
        const fill = divs[divs.length - 1];  // always the last/deepest div
        if (fill) {
            fill.click();
            return 'LIKED';
        }
    }

    // Strategy 2: find by aria-label text — stable across redesigns
    const allButtons = [...document.querySelectorAll('button')];
    const likeBtn = allButtons.find(b =>
        (b.getAttribute('aria-label') || '').toLowerCase().includes('like')
        && !b.getAttribute('aria-label').toLowerCase().includes('dislike')
    );
    if (!likeBtn) return 'LIKE_BUTTON_NOT_FOUND';
    if (likeBtn.getAttribute('aria-pressed') === 'true') return 'ALREADY_LIKED';
    likeBtn.click();
    return 'LIKED';
})()
"""
        like_result = await video_tab.evaluate(like_script)
        if like_result not in {"LIKED", "ALREADY_LIKED"}:
            print(f"  [WARN] GOLD like step issue: {like_result}")

        asyncio.create_task(_finish_watch_and_close(video_tab, watch_seconds))
    except Exception as e:
        # If the liking process crashes, close the tab immediately so it doesn't get stuck
        with contextlib.suppress(Exception):
            await video_tab.close()


async def run_purifier(
    classifier: BaseClassifier,
    execute: bool,
    headless: bool,
    max_videos: int,
    watch_seconds: int,
    scroll_cycles: int,
    auth_cookie_file: str,
    browser_channel: str,
    force_login: bool,
    use_ad_blocker: bool,
    ad_blocker_path: str,
) -> None:
    seen: set[str] = set()
    browser = await start_browser(
        headless=headless,
        browser_channel=browser_channel,
        use_ad_blocker=use_ad_blocker,
        ad_blocker_path=ad_blocker_path,
    )

    try:
        tab = await ensure_youtube_auth(
            browser=browser,
            auth_cookie_file=auth_cookie_file,
            headless=headless,
            force_login=force_login,
        )

        for cycle in range(scroll_cycles):
            print(f"\n=== Scroll cycle {cycle + 1}/{scroll_cycles} ===")
            await tab.evaluate("window.scrollBy(0, 1400)")
            await _sleep(1.5)

            candidates = await _extract_candidates(tab, max_videos=max_videos)
            print(f"Found {len(candidates)} visible candidates")

            for video in candidates:
                if video.url in seen:
                    continue
                seen.add(video.url)

                print(f"\nClassifying: {video.title} | {video.channel}")
                try:
                    result = classifier.classify(video)
                except Exception as exc:
                    print(f"  [WARN] Classification failed: {exc}")
                    continue

                print(f"-> {result.label} ({result.rationale})")
                if result.label == "TRASH":
                    try:
                        await _hide_video_as_not_interested(
                            tab=tab,
                            video_url=video.url,
                            execute=execute,
                        )
                    except Exception as exc:
                        print(f"  [WARN] TRASH action failed: {exc}")
                else:
                    try:
                        await _watch_and_like(
                            browser=browser,
                            url=video.url,
                            watch_seconds=watch_seconds,
                            execute=execute,
                        )
                    except Exception as exc:
                        print(f"  [WARN] GOLD action failed: {exc}")
    finally:
        with contextlib.suppress(Exception):
            await browser.sleep(2)
            await browser.stop()
