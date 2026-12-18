# Operations Copilot

An AI assistant that answers questions across a PostgreSQL database and company documents. Each answer shows where the facts came from. Broad database reads pause for review.

**Niranjanaa Kannan** · Python · LangGraph · Claude on Amazon Bedrock · OpenSearch · AWS Lambda

## A question that needs two sources

> How many consultants work on active projects, and what is the annual home office allowance for eligible staff?

| Source | What the assistant found |
| --- | --- |
| Staffing records | **3 consultants** work on active projects in the sample data. |
| Remote work policy, page 1 | Eligible staff can claim **up to $500 per year** for home office equipment. |

The database tells us who is assigned to a project. It says nothing about eligibility. Multiplying those two numbers would give a plausible budget the evidence cannot support.

## Try it locally

With Python 3.12, run these commands from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py all
python -m unittest discover -s tests -v
```

The [offline demo](demo.py) runs the LangGraph workflow, validates queries, executes permitted reads in SQLite, and checks source references. It uses fictional records, a fixed policy excerpt and scripted model responses. No AWS account or API key is needed.

| Scenario | Try it | What to look for |
| --- | --- | --- |
| Two sources | `python demo.py staffing` | The count and policy limit have separate citations. |
| Broad read | `python demo.py review` | The proposed SQL appears before any database read. |
| Write request | `python demo.py blocked` | The workflow blocks a request to delete records. |
| Missing information | `python demo.py unknown` | The assistant declines a live weather question. |

## How it works

```mermaid
flowchart TD
    R{"Which sources can answer?"}
    R -->|"Records or both"| V["Validate SQL"]
    R -->|"Documents only"| D["Search OpenSearch"]
    R -->|"Neither"| N["Decline"]
    V -->|"Broad read"| H["Pause for review"]
    H -->|"Approved"| P["Revalidate and read"]
    V -->|"Routine read"| P
    V -->|"Prohibited"| X["Block"]
    P -->|"Both"| D
    P -->|"Records only"| A["Combine evidence"]
    D --> A
    A --> C["Check source references"]
```

- **[Routing](runtime/orchestrator.py)** uses the last three turns to resolve follow-ups and selects SQL, document retrieval, both sources or neither.
- **[SQL review](runtime/confirmation.py)** binds approval to the proposed query, context and database target. The assistant checks the exact query again before executing it.
- **[Retrieval](runtime/retrieval_runtime.py)** verifies the selected corpus and searches document excerpts with 384-dimensional MiniLM embeddings.
- **[Answer synthesis](runtime/synthesis.py)** checks that the cited documents and excerpt numbers match the supplied evidence. It can return a partial answer if one source fails.

## What testing revealed

In an early AWS run, the assistant found the right equipment allowance but cited the wrong passage for an extra policy detail. The citation checker passed because the passage existed. I tightened the prompt to preserve the original source references and limit the answer to what the user asked, then reran five cases locally and on Lambda.

The original ten-question Lambda sample used **33 model calls** and about **$0.17 in estimated token charges**. Answer synthesis accounted for the largest share. The [evaluation notes](docs/evaluation.md) explain the measurement and its limits.

## Run against AWS

The [AWS setup notes](docs/aws.md) cover the Lambda entry point, PostgreSQL permissions, OpenSearch index and model assets. The repository includes the application code and fictional examples. The cloud infrastructure, original documents, credentials and raw traces stay outside the repository.
