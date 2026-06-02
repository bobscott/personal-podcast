from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Annotated, List, TypedDict

import typer
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from openai import OpenAI
from tavily import TavilyClient

_STYLE_GUIDE = (Path(__file__).parent / "anti-AI-slop.md").read_text(encoding="utf-8");

load_dotenv();

app = typer.Typer(help="Generate a recent-events podcast episode.");

openai_client = OpenAI();
tavily_client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"]);


class Story(TypedDict):
    title: str;
    url: str;
    content: str;
    score: float;


class PodcastState(TypedDict, total=False):
    topic: str;
    target_minutes: int;
    run_id: str;
    search_results: List[Story];
    research_brief: str;
    outline: str;
    script: str;
    audio_path: str;
    output_dir: str;


def slugify(value: str) -> str:
    value = value.lower().strip();
    value = re.sub(r"[^a-z0-9]+", "-", value);
    return value.strip("-");


def estimate_words(target_minutes: int) -> int:
    # Rough spoken-word estimate for a briefing podcast.
    return target_minutes * 140;


def collect_inputs(state: PodcastState) -> PodcastState:
    topic = state["topic"];
    run_id = f"{datetime.now().strftime('%Y-%m-%d')}-{slugify(topic)[:40]}";
    output_dir = Path("output") / run_id;
    output_dir.mkdir(parents=True, exist_ok=True);

    return {
        **state,
        "run_id": run_id,
        "output_dir": str(output_dir),
    };


def search_recent(state: PodcastState) -> PodcastState:
    topic = state["topic"];

    # Tavily supports a simple search() call and parameters like query/search_depth/topic.
    response = tavily_client.search(
        query=topic,
        topic="news",
        search_depth="advanced",
        max_results=5,
        include_raw_content=False,
    );

    raw_results = response.get("results", []);
    stories: List[Story] = [];

    for item in raw_results:
        stories.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", "") or "",
                "score": float(item.get("score", 0.0)),
            }
        );

    output_dir = Path(state["output_dir"]);
    (output_dir / "search_results.json").write_text(
        json.dumps(raw_results, indent=2),
        encoding="utf-8",
    );

    return {
        **state,
        "search_results": stories,
    };


def build_research_brief(state: PodcastState) -> PodcastState:
    topic = state["topic"];
    stories = state.get("search_results", []);

    if not stories:
        raise RuntimeError("No search results found.");

    story_bullets = "\n\n".join(
        [
            f"Story {idx + 1}\n"
            f"Title: {story['title']}\n"
            f"URL: {story['url']}\n"
            f"Summary: {story['content']}\n"
            for idx, story in enumerate(stories[:6])
        ]
    );

    prompt = f"""
You are preparing research for a 10-minute current-events podcast.

Topic: {topic}

Below are recent web results. Create a concise research brief with these sections:
1. Top developments
2. Important context
3. Tensions / uncertainty
4. Practical takeaway for listeners

Only use the supplied material. Do not invent facts.
Be concrete and compact.

Web results:
{story_bullets}
""".strip();

    response = openai_client.responses.create(
        model="gpt-5.4-mini",
        instructions=_STYLE_GUIDE,
        input=prompt,
    );

    research_brief = response.output_text.strip();

    output_dir = Path(state["output_dir"]);
    (output_dir / "research_brief.md").write_text(research_brief, encoding="utf-8");

    return {
        **state,
        "research_brief": research_brief,
    };


def create_outline(state: PodcastState) -> PodcastState:
    topic = state["topic"];
    target_minutes = state["target_minutes"];
    research_brief = state["research_brief"];

    prompt = f"""
Create an outline for a {target_minutes}-minute single-host podcast briefing.

Topic: {topic}

Use this research brief:
{research_brief}

Requirements:
- 4 to 5 segments
- Strong opening hook
- Clear transitions
- End with a practical takeaway
- Keep it suitable for spoken audio
""".strip();

    response = openai_client.responses.create(
        model="gpt-5.4-mini",
        input=prompt,
    );

    outline = response.output_text.strip();

    output_dir = Path(state["output_dir"]);
    (output_dir / "outline.md").write_text(outline, encoding="utf-8");

    return {
        **state,
        "outline": outline,
    };


def write_script(state: PodcastState) -> PodcastState:
    topic = state["topic"];
    target_minutes = state["target_minutes"];
    target_words = estimate_words(target_minutes);
    research_brief = state["research_brief"];
    outline = state["outline"];

    prompt = f"""
Write a spoken podcast script for a single host.

Topic: {topic}
Target length: about {target_minutes} minutes
Target word count: about {target_words} words

Use this outline:
{outline}

Use this research brief:
{research_brief}

Requirements:
- Sound natural when read aloud
- Short paragraphs
- Clear transitions
- No bullet points
- No stage directions
- No hypey language
- End with a concise closing thought
- Only include claims supported by the research brief
""".strip();

    response = openai_client.responses.create(
        model="gpt-5.4-mini",
        input=prompt,
    );

    script = response.output_text.strip();

    output_dir = Path(state["output_dir"]);
    (output_dir / "script.txt").write_text(script, encoding="utf-8");

    return {
        **state,
        "script": script,
    };


def render_tts(state: PodcastState) -> PodcastState:
    script = state["script"];
    output_dir = Path(state["output_dir"]);
    audio_path = output_dir / "episode.mp3";

    # OpenAI TTS supports streaming speech directly to a file.
    with openai_client.audio.speech.with_streaming_response.create(
        model="gpt-4o-mini-tts",
        voice="marin",
        input=script,
        instructions="Speak like a concise, confident podcast host with natural pacing.",
    ) as response:
        response.stream_to_file(audio_path);

    return {
        **state,
        "audio_path": str(audio_path),
    };


def save_manifest(state: PodcastState) -> PodcastState:
    output_dir = Path(state["output_dir"]);
    manifest = {
        "run_id": state["run_id"],
        "topic": state["topic"],
        "target_minutes": state["target_minutes"],
        "artifacts": {
            "search_results": str(output_dir / "search_results.json"),
            "research_brief": str(output_dir / "research_brief.md"),
            "outline": str(output_dir / "outline.md"),
            "script": str(output_dir / "script.txt"),
            "audio": state["audio_path"],
        },
    };

    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    );

    return state;


def build_graph():
    graph = StateGraph(PodcastState);

    graph.add_node("collect_inputs", collect_inputs);
    graph.add_node("search_recent", search_recent);
    graph.add_node("build_research_brief", build_research_brief);
    graph.add_node("create_outline", create_outline);
    graph.add_node("write_script", write_script);
    graph.add_node("render_tts", render_tts);
    graph.add_node("save_manifest", save_manifest);

    graph.add_edge(START, "collect_inputs");
    graph.add_edge("collect_inputs", "search_recent");
    graph.add_edge("search_recent", "build_research_brief");
    graph.add_edge("build_research_brief", "create_outline");
    graph.add_edge("create_outline", "write_script");
    graph.add_edge("write_script", "render_tts");
    graph.add_edge("render_tts", "save_manifest");
    graph.add_edge("save_manifest", END);

    return graph.compile();


@app.command()
def run(
    topic: str = typer.Option(..., help="Topic for the podcast, e.g. 'latest news in AI'"),
    minutes: int = typer.Option(10, help="Target episode length in minutes"),
) -> None:
    graph = build_graph();

    result = graph.invoke(
        {
            "topic": topic,
            "target_minutes": minutes,
        }
    );

    typer.echo(f"Done. Output folder: {result['output_dir']}");
    typer.echo(f"Audio file: {result['audio_path']}")


if __name__ == "__main__":
    app();