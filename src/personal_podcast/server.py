from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .main import build_graph

app = FastAPI(title="Personal Podcast")

_output_dir = Path("output")
_output_dir.mkdir(exist_ok=True)
app.mount("/output", StaticFiles(directory="output"), name="output")

_NODE_LABELS: dict[str, str] = {
    "collect_inputs": "Setting up run directory",
    "search_recent": "Searching recent news",
    "build_research_brief": "Building research brief",
    "create_outline": "Creating outline",
    "write_script": "Writing script",
    "render_tts": "Rendering audio",
    "save_manifest": "Saving manifest",
}


class GenerateRequest(BaseModel):
    topic: str
    minutes: int = 10


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


def _stream_podcast(topic: str, minutes: int):
    graph = build_graph()
    accumulated: dict = {}

    try:
        for chunk in graph.stream({"topic": topic, "target_minutes": minutes}):
            node_name = next(iter(chunk))
            accumulated.update(chunk[node_name])
            yield _sse({"stage": node_name, "label": _NODE_LABELS.get(node_name, node_name)})

        audio_path = accumulated.get("audio_path", "")
        audio_url = "/" + audio_path.replace("\\", "/") if audio_path else ""
        yield _sse({"stage": "done", "audio_url": audio_url})

    except Exception as exc:
        yield _sse({"stage": "error", "message": str(exc)})


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


@app.post("/generate")
def generate(request: GenerateRequest):
    return StreamingResponse(
        _stream_podcast(request.topic, request.minutes),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def main() -> None:
    import uvicorn
    uvicorn.run("personal_podcast.server:app", host="0.0.0.0", port=8000, reload=True)
