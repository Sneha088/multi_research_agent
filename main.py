import sys
import os
import time
import logging
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from rich.console import Console
from rich.rule import Rule
from rich.panel import Panel
from rich import box

from utils.helpers import (
    print_step, print_success, print_warning,
    print_info, print_error, print_divider
)

from agents.planner import run_planner
from agents.search import run_search
from agents.reader import run_reader
from agents.report import run_report
from agents.critic import run_critic
from agents.improver import run_improver

# ─────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────
console = Console()

BANNER = """
╔══════════════════════════════════════════════════════════════╗
║       🤖  MULTI-AGENT AUTONOMOUS RESEARCH SYSTEM  🤖        ║
║          Powered by Groq LLaMA 3 70B + Academic APIs         ║
╚══════════════════════════════════════════════════════════════╝
"""

SCORE_THRESHOLD = 8
MAX_IMPROVE_ROUNDS = 2
OUTPUT_DIR = "output"
MAX_SEARCH_RETRIES = 2

# 🔥 UPDATED: reduce API load
SEARCH_KW_LIMIT = 2
SEARCH_TOTAL_LIMIT = 10

# ─────────────────────────────────────────
# LOGGING SETUP
# ─────────────────────────────────────────
os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    filename="logs/run.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

# ─────────────────────────────────────────
# ENV VALIDATION
# ─────────────────────────────────────────
def validate_env():
    required_keys = ["GROQ_API_KEY"]
    missing = [key for key in required_keys if not os.getenv(key)]

    if missing:
        print_error(f"Missing environment variables: {', '.join(missing)}")
        sys.exit(1)

# ─────────────────────────────────────────
# SAVE REPORT
# ─────────────────────────────────────────
def save_report(report: str, query: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = "".join(c for c in query[:40] if c.isalnum() or c in " _-").strip().replace(" ", "_")

    filename = f"{OUTPUT_DIR}/report_{safe_query}_{timestamp}.md"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"<!-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} -->\n")
        f.write(f"<!-- Query: {query} -->\n\n")
        f.write(report)

    logging.info(f"Report saved to {filename}")
    return filename

# ─────────────────────────────────────────
# VALIDATORS
# ─────────────────────────────────────────
def validate_plan(plan):
    if not plan or not isinstance(plan, dict):
        raise ValueError("Planner output is invalid.")
    if "keywords" not in plan or not plan["keywords"]:
        raise ValueError("Planner returned empty keywords.")

def validate_score(score):
    try:
        score = int(score)
        if 1 <= score <= 10:
            return score
    except:
        pass
    return 5

# ─────────────────────────────────────────
# PIPELINE
# ─────────────────────────────────────────
def run_pipeline(query: str):
    console.print(BANNER, style="bold cyan")
    console.print(f'[bold]Research Query:[/bold] [italic cyan]"{query}"[/italic cyan]\n')
    console.print(Rule(style="dim"))

    logging.info(f"Starting pipeline for query: {query}")
    start_time = time.time()

    try:
        # STEP 1: PLANNER
        print_step(1, "PlannerAgent", "Decomposing query")
        plan = run_planner(query)
        validate_plan(plan)

        # STEP 2: SEARCH (with retry)
        print_step(2, "SearchAgent", "Fetching papers")

        papers = []
        for attempt in range(MAX_SEARCH_RETRIES):
            papers = run_search(
                plan,
                max_per_keyword=SEARCH_KW_LIMIT,
                max_total=SEARCH_TOTAL_LIMIT
            )

            if papers:
                break

            print_warning(f"Retry {attempt + 1}: No papers found, retrying...")
            logging.warning("Search retry triggered")

            # 🔥 ADD delay to avoid rate limits
            time.sleep(2)

        if not papers:
            print_error("Search failed after retries.")
            return

        # STEP 3: READER
        print_step(3, "ReaderAgent", f"Processing {len(papers)} papers")
        enriched_papers = run_reader(papers, query)

        if not enriched_papers:
            raise ValueError("Reader returned empty results")

        # STEP 4: REPORT
        print_step(4, "ReportAgent", "Generating report")
        report = run_report(enriched_papers, plan, query)

        if not report or len(report) < 100:
            raise ValueError("Report generation failed or too short")

        # STEP 5: CRITIC
        print_step(5, "CriticAgent", "Evaluating report")
        feedback = run_critic(report, query)

        score = validate_score(feedback.get("score", 5))

        # STEP 6: IMPROVER LOOP
        improve_round = 0

        while score < SCORE_THRESHOLD and improve_round < MAX_IMPROVE_ROUNDS:
            improve_round += 1

            print_step(
                6,
                "ImproverAgent",
                f"Improving report (Round {improve_round}) — score: {score}"
            )

            report = run_improver(report, feedback, enriched_papers, query)

            print_step(5, "CriticAgent", "Re-evaluating improved report")
            feedback = run_critic(report, query)
            score = validate_score(feedback.get("score", 5))

        if improve_round == 0:
            print_warning(f"Score {score} ≥ threshold — no improvement needed.")

        # SAVE OUTPUT
        output_path = save_report(report, query)

        elapsed = time.time() - start_time

        console.print()
        console.print(Rule(style="bold green"))
        console.print(Panel(
            f"[bold green]✅ RESEARCH COMPLETE[/bold green]\n\n"
            f"Query: {query}\n"
            f"Papers: {len(enriched_papers)}\n"
            f"Score: {score}/10\n"
            f"Rounds: {improve_round}\n"
            f"Time: {elapsed:.1f}s\n"
            f"Saved: [cyan]{output_path}[/cyan]",
            title="📄 Summary",
            box=box.ROUNDED,
            expand=False,
        ))

        logging.info("Pipeline completed successfully")

    except Exception as e:
        print_error(f"Pipeline failed: {str(e)}")
        logging.error(f"Pipeline error: {str(e)}", exc_info=True)

# ─────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────
def main():
    validate_env()

    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        console.print("[bold cyan]Multi-Agent Research System[/bold cyan]")
        query = input("Enter your research query: ").strip()

        if not query:
            print_error("Query cannot be empty.")
            sys.exit(1)

    run_pipeline(query)

if __name__ == "__main__":
    main()