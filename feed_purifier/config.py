from dataclasses import dataclass
import os
from dotenv import load_dotenv


def _env_bool(name: str, default: bool) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    classifier_provider: str
    ollama_base_url: str
    ollama_model: str
    openai_api_key: str
    openai_model: str
    auth_cookie_file: str
    browser_channel: str
    openai_base_url: str
    use_ad_blocker: bool
    ad_blocker_path: str


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        classifier_provider=os.getenv("CLASSIFIER_PROVIDER", "ollama").strip().lower(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip(),
        ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        auth_cookie_file=os.getenv("AUTH_COOKIE_FILE", "yt_auth_state.json").strip(),
        browser_channel=os.getenv("BROWSER_CHANNEL", "chrome").strip(),
        openai_base_url=os.getenv(
            "OPENAI_BASE_URL", "https://api.openai.com/v1/"
        ).strip(),
        use_ad_blocker=_env_bool("USE_AD_BLOCKER", True),
        ad_blocker_path=os.getenv("AD_BLOCKER_PATH", "./youtube_adblocker").strip(),
    )
