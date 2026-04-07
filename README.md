# Feed Purifier

Feed Purifier automates YouTube Home feed cleanup with Zendriver:

- Extracts visible videos from the Home feed with Zendriver
- Classifies each video as `TRASH` or `GOLD` via LLM (`Ollama` or `OpenAI`)
- Executes action:
  - `TRASH` -> click `Not interested`
  - `GOLD` -> open, watch, like, close

## Safety default

By default the tool runs in **dry-run mode** (no clicks). Use `--execute` to perform real actions (perform clicks).

## Setup

1. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Configure environment by copying `.env.example` to `.env` and editing values:

```bash
cp .env.example .env
```

Example for Ollama:

```bash
CLASSIFIER_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1
```

Example for OpenAI:

```bash
CLASSIFIER_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o-mini
```

Note: For custom OpenAI-compatible endpoints, set the base URL:

```bash
OPENAI_BASE_URL=http://localhost:4144
```

3. Run:

```bash
python -m feed_purifier.main --execute --watch-seconds 120 --max-videos 20
```


After login

- Delete the cookies marked with red recktangle in the screenshot to remain logged in to YouTube.
- Once you've removed the marked cookies, press Enter in the login terminal to save the authenticated cookies and continue.

![cookies screenshot](image-1.png)

![cookies marked](image.png)

Use a custom cookie file path explicitly:

```bash
python -m feed_purifier.main --auth-cookies ./yt_auth_state.json
```
To dry ran:

```bash
python -m feed_purifier.main --watch-seconds 120 --max-videos 20
```
Force login:

```bash
python -m feed_purifier.main --login
```

## System prompt

**Where:** [feed_purifier/classifier.py](feed_purifier/classifier.py#L12)

**Tip:** Edit the `SYSTEM_PROMPT` (the prompt string near the top of the file) to customize how videos are classified.

## Notes

- YouTube UI changes can break selectors over time.

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

