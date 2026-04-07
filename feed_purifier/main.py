from __future__ import annotations

import argparse
import asyncio

from .classifier import BaseClassifier, OllamaClassifier, OpenAIClassifier
from .config import load_settings
from .youtube_bot import run_purifier


def build_classifier() -> BaseClassifier:
    settings = load_settings()

    if settings.classifier_provider == "openai":
        return OpenAIClassifier(
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            base_url=settings.openai_base_url,
        )
    if settings.classifier_provider == "ollama":
        return OllamaClassifier(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
        )
    raise ValueError(f"Unsupported CLASSIFIER_PROVIDER: {settings.classifier_provider}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Feed Purifier")
    parser.add_argument(
        "--execute", action="store_true", help="Perform real clicks/actions"
    )
    parser.add_argument("--headless", action="store_true", help="Run browser headless")
    parser.add_argument(
        "--max-videos", type=int, default=15, help="Max visible cards to process"
    )
    parser.add_argument(
        "--watch-seconds", type=int, default=120, help="Watch time for GOLD videos"
    )
    parser.add_argument(
        "--scroll-cycles", type=int, default=3, help="How many feed scroll rounds"
    )
    parser.add_argument(
        "--auth-cookies",
        type=str,
        default="",
        help="Path to auth cookie file (default from env: AUTH_COOKIE_FILE)",
    )
    parser.add_argument(
        "--browser-channel",
        type=str,
        default="",
        help="Zendriver browser type (default from env: chrome)",
    )
    parser.add_argument(
        "--login",
        action="store_true",
        help="Force interactive login window and refresh saved cookies",
    )
    parser.add_argument(
        "--use-ad-blocker",
        dest="use_ad_blocker",
        action="store_true",
        default=None,
        help="Enable ad blocker extension (default from env: USE_AD_BLOCKER=true)",
    )
    parser.add_argument(
        "--no-ad-blocker",
        dest="use_ad_blocker",
        action="store_false",
        help="Disable ad blocker extension",
    )
    parser.add_argument(
        "--ad-blocker-path",
        type=str,
        default="",
        help="Path to unpacked ad blocker extension (default from env: ./youtube_adblocker)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    settings = load_settings()
    classifier = build_classifier()

    asyncio.run(
        run_purifier(
            classifier=classifier,
            execute=args.execute,
            headless=args.headless,
            max_videos=args.max_videos,
            watch_seconds=args.watch_seconds,
            scroll_cycles=args.scroll_cycles,
            auth_cookie_file=args.auth_cookies or settings.auth_cookie_file,
            browser_channel=args.browser_channel or settings.browser_channel,
            force_login=args.login,
            use_ad_blocker=(
                settings.use_ad_blocker
                if args.use_ad_blocker is None
                else args.use_ad_blocker
            ),
            ad_blocker_path=args.ad_blocker_path or settings.ad_blocker_path,
        )
    )


if __name__ == "__main__":
    main()
