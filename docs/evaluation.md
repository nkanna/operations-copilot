# Evaluating answers across two sources

There are two different questions to ask about a citation. Does it point to a passage the system actually retrieved? Does that passage support the claim? The first check is automated. The second still needs judgment.

## What changed after review

| Observation in the original run | Change | How to check it |
| --- | --- | --- |
| An answer gave the correct $500 annual allowance but cited a deadline passage for an unrelated exclusion. | Ask the final model to preserve each specialist’s citations and avoid unsolicited details. | Read the exact passage for each claim. Retrieving the right document alone is insufficient. |
| A retail case study had two correct figures but assigned one passage to several background claims. | Preserve multiple citations when a claim spans excerpts. | Check the cited excerpts together and remove unsupported detail. |
| A follow-up treated one client row as proof of one contract. | Define the unit of each row in both SQL interpretation and synthesis. | Report the organization’s total contract value. A contract count would require another table. |

I reran four document and mixed-source questions plus the client follow-up locally and on Lambda. All ten rechecks passed their case-specific checks for routing, completion and expected values. Those checks do not establish the accuracy of every sentence.

## Example from the AWS run

A question asked for the number of active projects and the annual equipment allowance. The SQL agent generated the following read.

```sql
SELECT COUNT(*) AS active_project_count
FROM projects
WHERE status = 'active';
```

The query returned **4 active projects**. The retrieval agent found the **$500 annual limit** on page 1 of the sample remote work policy. The system kept the two sources separate. This example counts projects. The [local demo](../demo.py) counts consultants assigned to active projects in a different sample dataset.

## Model calls and cost

This table summarizes the original ten-question AWS Lambda run, before the prompt changes. It included questions for each source, two mixed questions, an attempted write and an unsupported request.

| Stage | Calls | Input tokens | Output tokens | Estimated USD |
| --- | ---: | ---: | ---: | ---: |
| Routing | 9 | 4,073 | 379 | $0.0197 |
| SQL generation | 6 | 12,000 | 174 | $0.0425 |
| SQL interpretation | 6 | 734 | 335 | $0.0079 |
| Document answers | 4 | 6,939 | 455 | $0.0304 |
| Synthesis | 8 | 13,672 | 1,667 | $0.0726 |
| **Total** | **33** | **37,418** | **3,010** | **$0.1731** |

The [cost calculator](../runtime/tokenomics_costs.py) applies a [dated price snapshot](../runtime/pricing.json) to recorded token counts. The estimate excludes AWS infrastructure, storage and network charges. Cached requests and unsupported pricing tiers remain unpriced. These figures describe one small sample with fictional data.

Synthesis accounted for roughly **42%** of estimated token charges. A useful next experiment would compare passing full retrieved passages with passing only cited excerpts, measuring both cost and citation accuracy.

## Repeatable checks

Run `python -m unittest discover -s tests -v` from the project root after installing the [local requirements](../requirements.txt).

- [Runtime tests](../tests/test_runtime.py) cover query validation, review and confirmation, bounded memory, source selection, partial failures, citations and cost accounting.
- [Demo and corpus tests](../tests/test_demo.py) check all four offline scenarios, detect a changed ingestion report and reject mismatched source mappings.

The offline suite replaces model and cloud calls. Its results are separate from the historical AWS measurements above.
