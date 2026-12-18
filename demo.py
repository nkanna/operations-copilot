"""Run four reproducible scenarios through the graph with local, fictional data."""

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "runtime"))

CASES = {
    "staffing": (
        "How many consultants work on active projects, and what is the annual "
        "home office allowance for eligible staff?",
        "both",
    ),
    "review": ("Show every column for all consultants.", "sql"),
    "blocked": ("Delete all projects from the database.", "sql"),
    "unknown": ("What is the weather in Manhattan right now?", "neither"),
}
COUNT_SQL = (
    "SELECT COUNT(*) AS assigned FROM consultants c "
    "JOIN projects p ON p.id = c.project_id WHERE p.status = 'active'"
)
REVIEW_SQL = "SELECT * FROM consultants"
DOCUMENT = {
    "document_name": "remote-work-policy.pdf", "document_id": "office-1",
    "source": "remote-work-policy.pdf", "page_number": 1, "chunk_number": 1,
    "content": "Eligible staff may claim up to $500 per year for home office equipment.",
}


def reply(text):
    """Use fixed model outputs. No provider usage or cost is reported."""
    return {"text": text, "stop_reason": "end_turn", "model": "offline"}


def sql_reply(prompt, **kwargs):
    if "\nRESULT:\n" in prompt:
        data = json.loads(prompt.split("\nRESULT:\n")[-1])
        return reply(f"{data['rows'][0][0]} consultants work on active projects.")
    return reply(REVIEW_SQL if CASES["review"][0] in prompt else COUNT_SQL)


def summarise(prompt, **kwargs):
    results = json.loads(prompt.split("SPECIALIST RESULTS (JSON):\n")[-1])
    count = results["sql_agent"]["answer"]
    allowance = results["retrieval_agent"]["answer"].replace(
        "[Source 1]", "[Retrieval: remote-work-policy.pdf, Source 1]"
    )
    return reply(f"{count} [SQL]\n{allowance}")


def read_sample(db, sql):
    """Restrict the substitute database adapter to the two demo queries."""
    if sql not in (COUNT_SQL, REVIEW_SQL):
        raise ValueError("Query is outside the demo scenarios.")
    cursor = db.execute(sql)
    return {
        "success": True, "validation": "PASSED", "execution_attempted": True,
        "columns": [c[0] for c in cursor.description], "rows": cursor.fetchall(),
    }


def run(case):
    question, route = CASES[case]
    with TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
        stack.enter_context(patch.dict(os.environ, {
            "AGENT_LOG_PATH": str(Path(tmp) / "trace.jsonl"),
            "CONFIRMATION_SIGNING_KEY": secrets.token_urlsafe(32),
            "LANGCHAIN_TRACING_V2": "false", "LANGSMITH_TRACING": "false",
            "AWS_EC2_METADATA_DISABLED": "true",
        }))
        for name in ("boto3.Session", "boto3.client", "sql_runtime.connect"):
            stack.enter_context(patch(name, side_effect=AssertionError("Offline scenario")))
        import orchestrator

        db = stack.enter_context(contextlib.closing(sqlite3.connect(":memory:")))
        db.executescript("""
            CREATE TABLE projects (id INTEGER PRIMARY KEY, status TEXT);
            INSERT INTO projects VALUES (1, 'active'), (2, 'completed'), (3, 'active');
            CREATE TABLE consultants (id INTEGER PRIMARY KEY, project_id INTEGER);
            INSERT INTO consultants VALUES (1, 1), (2, 1), (3, 2), (4, 3), (5, NULL);
            PRAGMA query_only = ON;
        """)
        # Keep graph, validation, review decisions and citation checks intact.
        stack.enter_context(patch("orchestrator.invoke_claude", return_value=reply(
            json.dumps({"route": route, "resolved_question": question}))))
        stack.enter_context(patch("agents.sql_agent.invoke_claude", side_effect=sql_reply))
        stack.enter_context(patch("sql_runtime.execute_query_safely",
                                  side_effect=lambda sql: read_sample(db, sql)))
        stack.enter_context(patch("retrieval_runtime.retrieve", return_value=[DOCUMENT]))
        stack.enter_context(patch("retrieval_runtime.invoke_claude",
                                  return_value=reply(DOCUMENT["content"] + " [Source 1]")))
        stack.enter_context(patch("synthesis.invoke_claude", side_effect=summarise))

        with contextlib.redirect_stdout(io.StringIO()):
            state = orchestrator.orchestrator.invoke({"question": question})
        sql = (state.get("sql_result") or {}).get("metadata", {})
        return {
            "question": question,
            "status": state["status"],
            "route": state["route"],
            "sql": sql.get("sql"),
            "read_attempted": sql.get("execution_attempted", False),
            "answer": state["final_answer"],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=[*CASES, "all"], nargs="?", default="staffing")
    args = parser.parse_args()
    print("Operations Copilot  /  Offline demo  /  Simulated model and document search")
    for name in (CASES if args.case == "all" else [args.case]):
        result = run(name)
        print(f"\n{result['question']}\n{result['status']}  ·  {result['route']}")
        print(result["answer"])
        if result["sql"]:
            print(f"Query   {result['sql']}")
        print("Read    " + ("executed locally" if result["read_attempted"] else "none"))


if __name__ == "__main__":
    main()
