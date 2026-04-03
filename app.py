import os
import sys
import uuid
import time
import queue
import threading
import logging
import asyncio
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sse_starlette.sse import EventSourceResponse
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────
# Agents
# ─────────────────────────────────────────
from utils.helpers import print_step  # noqa
from agents.planner import run_planner
from agents.search import run_search
from agents.reader import run_reader
from agents.report import run_report
from agents.critic import run_critic
from agents.improver import run_improver

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
SCORE_THRESHOLD = 8            # only run improver if score < 8
MAX_IMPROVE_ROUNDS = 1          # 1 improvement round max
OUTPUT_DIR = "output"
MAX_SEARCH_RETRIES = 2
SEARCH_KW_LIMIT = 2
SEARCH_TOTAL_LIMIT = 5          # fetch only top 5 papers to avoid rate limits
READER_PAPER_LIMIT = 5          # pass at most 5 papers through the pipeline
MAX_RUNTIME = 300              # extended timeout for safe completion

os.makedirs("logs", exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

logging.basicConfig(
    filename="logs/run.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# ─────────────────────────────────────────
# JOB STORE
# ─────────────────────────────────────────
JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()


def new_job() -> str:
    job_id = str(uuid.uuid4())
    with JOBS_LOCK:
        JOBS[job_id] = {
            "status": "queued",
            "log_queue": queue.Queue(),
            "report": None,
            "error": None,
            "papers_count": 0,
            "score": None,
            "output_path": None,
        }
    return job_id


def log_event(job_id: str, event_type: str, message: str):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if job:
        job["log_queue"].put({"type": event_type, "msg": message})


def cleanup_jobs():
    """Keep only last 20 jobs."""
    with JOBS_LOCK:
        if len(JOBS) > 20:
            oldest = list(JOBS.keys())[0]
            JOBS.pop(oldest, None)


def save_report(report: str, query: str) -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = "".join(c for c in query[:40] if c.isalnum() or c in " _-").strip().replace(" ", "_")
    filename = f"{OUTPUT_DIR}/report_{safe_query}_{timestamp}.md"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"<!-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} -->\n")
        f.write(f"<!-- Query: {query} -->\n\n")
        f.write(report)

    return filename

# ─────────────────────────────────────────
# PIPELINE (ASYNC)
# ─────────────────────────────────────────
def run_pipeline_async(job_id: str, query: str):
    job = JOBS[job_id]
    job["status"] = "running"
    start = time.time()

    try:
        # STEP 1
        log_event(job_id, "step", "1:PlannerAgent:Decomposing query")
        plan = run_planner(query)

        if not plan or not plan.get("keywords"):
            raise ValueError("Planner returned empty plan")

        log_event(job_id, "step_done", f"1:Found {len(plan['keywords'])} keywords")

        # STEP 2
        log_event(job_id, "step", "2:SearchAgent:Fetching papers")

        papers = []
        for attempt in range(MAX_SEARCH_RETRIES):
            if time.time() - start > MAX_RUNTIME:
                raise TimeoutError("Pipeline timeout")

            papers = run_search(plan, SEARCH_KW_LIMIT, SEARCH_TOTAL_LIMIT)

            if papers:
                break

            log_event(job_id, "warn", f"Retry {attempt+1}: No papers found")
            time.sleep(2)

        if not papers:
            raise ValueError("Search failed after retries")

        # Cap to top N papers to reduce API calls & avoid rate limits
        papers = papers[:READER_PAPER_LIMIT]
        job["papers_count"] = len(papers)
        log_event(job_id, "step_done", f"2:Retrieved {len(papers)} papers")

        # STEP 3
        log_event(job_id, "step", f"3:ReaderAgent:Processing {len(papers)} papers")
        enriched = run_reader(papers, query)

        if not enriched:
            raise ValueError("Reader failed")
        
        log_event(job_id, "step_done", f"3:Analyzed {len(enriched)} papers")

        # STEP 4
        log_event(job_id, "step", "4:ReportAgent:Generating report")
        report = run_report(enriched, plan, query)

        if not report or len(report) < 100:
            raise ValueError("Report too short")
            
        log_event(job_id, "step_done", "4:Report generated")

        # Save report immediately so it's never lost even if later steps fail
        job["report"] = report

        # STEP 5
        log_event(job_id, "step", "5:CriticAgent:Evaluating")
        feedback = run_critic(report, query)

        score = int(feedback.get("score", 5))
        score = max(1, min(score, 10))
        job["score"] = score
        
        log_event(job_id, "step_done", f"5:Scored {score}/10")

        # STEP 6 — wrap each round individually so a rate-limit crash
        # on round N doesn't discard the already-improved report
        rounds = 0
        while score < SCORE_THRESHOLD and rounds < MAX_IMPROVE_ROUNDS:
            rounds += 1
            log_event(job_id, "step", f"6:ImproverAgent:Round {rounds}")
            try:
                improved = run_improver(report, feedback, enriched, query)
                feedback = run_critic(improved, query)
                score = int(feedback.get("score", 5))
                score = max(1, min(score, 10))
                report = improved
                job["report"] = report   # keep latest best version
                job["score"] = score
                log_event(job_id, "step_done", f"6:Improved to {score}/10")
            except Exception as improve_err:
                log_event(job_id, "warn", f"ImproverAgent round {rounds} failed ({improve_err}). Using best report so far.")
                break  # stop improving, keep what we have

        # SAVE
        path = save_report(report, query)

        job.update({
            "status": "done",
            "report": report,
            "output_path": path
        })

        elapsed = time.time() - start
        log_event(job_id, "done", f"Completed in {elapsed:.1f}s")

    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)
        logging.error(f"Job {job_id} failed: {e}", exc_info=True)
        # If we already have a report (e.g. report generated but critic/saver crashed)
        # still surface it so the user can see it instead of a blank screen
        if job.get("report"):
            path = save_report(job["report"], query)
            job["output_path"] = path
            job["status"] = "done"   # allow frontend to load the report
            elapsed = time.time() - start
            log_event(job_id, "done", f"Completed with warnings in {elapsed:.1f}s")
        else:
            log_event(job_id, "error", f"Pipeline failed: {str(e)}")

    finally:
        cleanup_jobs()

# ─────────────────────────────────────────
# FASTAPI
# ─────────────────────────────────────────
BASE_DIR = Path(__file__).parent

app = FastAPI(title="Multi-Agent Research System")

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/research")
async def start_research(query: str = Form(...)):
    if not query.strip():
        return JSONResponse({"error": "Query cannot be empty"}, status_code=400)

    if len(query) > 300:
        return JSONResponse({"error": "Query too long"}, status_code=400)

    if not os.getenv("GROQ_API_KEY"):
        return JSONResponse({"error": "Missing GROQ_API_KEY"}, status_code=500)

    job_id = new_job()

    threading.Thread(
        target=run_pipeline_async,
        args=(job_id, query.strip()),
        daemon=True
    ).start()

    return {"job_id": job_id}


@app.get("/stream/{job_id}")
async def stream(request: Request, job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    async def generator():
        while True:
            if await request.is_disconnected():
                break

            try:
                item = job["log_queue"].get_nowait()
                yield {"event": item["type"], "data": item["msg"]}

                if item["type"] in ("done", "error"):
                    break

            except queue.Empty:
                yield {"event": "ping", "data": ""}
                await asyncio.sleep(0.5)

    return EventSourceResponse(generator())


@app.get("/report/{job_id}")
async def get_report(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return JSONResponse({"error": "Not found"}, status_code=404)

    return {
        "status": job.get("status"),
        "report": job.get("report"),
        "error": job.get("error"),
        "papers_count": job.get("papers_count"),
        "score": job.get("score"),
        "output_path": job.get("output_path"),
    }


@app.get("/reports")
async def list_reports():
    files = []
    for f in sorted(Path(OUTPUT_DIR).glob("*.md"), reverse=True)[:20]:
        stat = f.stat()
        files.append({
            "name": f.name,
            "size": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
        })

    return {"reports": files}


@app.get("/report-file/{filename}")
async def get_report_file(filename: str):
    file_path = Path(OUTPUT_DIR) / Path(filename).name

    if not file_path.exists():
        return JSONResponse({"error": "File not found"}, status_code=404)

    return {
        "filename": file_path.name,
        "content": file_path.read_text(encoding="utf-8")
    }