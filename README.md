# Personal Podcast

`personal-podcast` is an experiment for generating short podcast-style audio briefings on news and research topics. The current prototype takes a topic, gathers recent coverage, turns that research into a structured brief and script, and then renders an audio episode.

This project is currently a proof of concept. It is useful for exploring the workflow and the developer experience, but it should not be treated as a production-ready podcast pipeline.

## What It Does

Given a topic like `latest news in AI` or `recent robotics research`, the CLI:

1. Searches for recent web results with Tavily
2. Builds a research brief from the returned sources
3. Generates a podcast outline
4. Writes a single-host script
5. Renders the script to speech as an MP3
6. Saves all generated artifacts to an `output/` folder

Each run creates a dated output directory containing:

- `search_results.json`
- `research_brief.md`
- `outline.md`
- `script.txt`
- `episode.mp3`
- `manifest.json`

## Tech Stack

This project is a small Python CLI application built with:

- Python 3.14+
- [Typer](https://typer.tiangolo.com/) for the command-line interface
- [LangGraph](https://www.langchain.com/langgraph) for the step-by-step generation pipeline
- [OpenAI](https://platform.openai.com/) for research synthesis, outline generation, script writing, and text-to-speech
- [Tavily](https://tavily.com/) for recent news/web search
- `python-dotenv` for local environment variable loading
- `uv` for dependency management

## Running The Project

### Prerequisites

- Python 3.14+
- [`uv`](https://docs.astral.sh/uv/)
- An OpenAI API key
- A Tavily API key

### Setup

Create a `.env` file in the project root with:

```env
OPENAI_API_KEY=your_openai_api_key
TAVILY_API_KEY=your_tavily_api_key
```

Install dependencies:

```bash
uv sync
```

### Run

Generate a podcast episode from the CLI:

```bash
uv run python -m personal_podcast.main run --topic "latest news in AI" --minutes 10
```

You can replace the topic and target length as needed.

After a successful run, the generated files will be written to:

```bash
output/<date>-<topic-slug>/
```

### Web UI

Generate a podcast from the web UI:

```bash
uv run uvicorn personal_podcast.server:app --reload
```

After application startup completes you can view the web UI at http://localhost:8000/

## Current Status

This repository is intentionally narrow in scope right now. It is a proof of concept for testing whether a personal podcast workflow can be stitched together from search, LLM-based research synthesis, script generation, and TTS.

Current limitations include:

- It only supports a single CLI-driven workflow
- It depends on external APIs and valid credentials
- It does not yet include source verification beyond the returned search results
- It does not have production hardening, scheduling, publishing, or editing tools
- It is optimized for experimentation rather than reliability
