"""Run the synthetic golden set against a live clinical RAG API and print a score summary.

The target service must read a scratch database that holds the fixture tables from golden.yaml
(`--print-fixture-sql` prints the statements). Answers come from the configured model provider, so
only fixture data may be present in that database.

Environment:
  RAG_API_TOKEN        bearer token for /ask (required)
  EVAL_DATABASE_URL    libpq URL of the scratch database, read-only role (required unless --skip-sql)
"""
import argparse
import json
import os
import sys
import urllib.request
import uuid

from evals.scorer import GOLDEN_PATH, fixture_statements, load_golden, score_case, summarize

_ASK_TIMEOUT_SECONDS = 360


def ask(api_url: str, token: str, question: str) -> dict:
    request = urllib.request.Request(
        api_url.rstrip("/") + "/ask",
        data=json.dumps({"question": question, "thread_id": f"golden-{uuid.uuid4()}"}).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "X-User": "golden-eval",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=_ASK_TIMEOUT_SECONDS) as response:
        return json.loads(response.read())


def database_executor(database_url: str):
    import psycopg

    def execute(sql: str):
        with psycopg.connect(database_url, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("SET default_transaction_read_only = on")
                cur.execute(sql)
                return [column.name for column in cur.description], cur.fetchall()

    return execute


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api-url", default="http://127.0.0.1:8010")
    parser.add_argument("--golden", default=str(GOLDEN_PATH))
    parser.add_argument("--min-pass-rate", type=float, default=1.0)
    parser.add_argument("--skip-docs", action="store_true", help="skip cases that need indexed fixture records")
    parser.add_argument("--print-fixture-sql", action="store_true", help="print fixture statements for a scratch database")
    parser.add_argument("--schema", default="trial")
    args = parser.parse_args()

    golden = load_golden(args.golden)
    if args.print_fixture_sql:
        for statement, params in fixture_statements(golden["fixture"], args.schema):
            for value in params:
                statement = statement.replace("?", "'" + str(value).replace("'", "''") + "'", 1)
            print(statement + ";")
        return 0

    token = os.environ.get("RAG_API_TOKEN")
    database_url = os.environ.get("EVAL_DATABASE_URL")
    if not token or not database_url:
        print("RAG_API_TOKEN and EVAL_DATABASE_URL must be set.", file=sys.stderr)
        return 2

    execute = database_executor(database_url)
    scores = []
    for case in golden["cases"]:
        if args.skip_docs and case["route"] == "docs":
            continue
        score = score_case(case, ask(args.api_url, token, case["question"]), execute)
        scores.append(score)
        print(f"{'PASS' if score.passed else 'FAIL'} {score.case_id} {' '.join(score.notes)}")

    summary = summarize(scores)
    print(json.dumps(summary, indent=2))
    return 0 if summary["cases"] and summary["pass_rate"] >= args.min_pass_rate else 1


if __name__ == "__main__":
    sys.exit(main())
