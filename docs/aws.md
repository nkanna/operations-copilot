# AWS runtime

The original deployment used a private Lambda function with Python 3.12 on Linux x86-64. The application expects existing resources. For a quick local run, use the [offline demo](../README.md#try-it-locally).

## Runtime components

| Component | Configuration |
| --- | --- |
| AWS Lambda | Package the contents of `runtime/` at the function root. Set the handler to `lambda_handler.handler`. Use [requirements-aws.txt](../requirements-aws.txt) for the runtime dependencies. |
| Amazon Bedrock | The [model adapter](../runtime/bedrock_client.py) accepts a full inference profile ARN in `BEDROCK_MODEL_ID`. Its default uses the calling account and US Claude Sonnet 4.6 profile. |
| PostgreSQL on RDS | Use the four tables in [SCHEMA.md](../runtime/SCHEMA.md). Grant the application user read access to those tables only. Include the RDS CA bundle as `rds-ca.pem` at the function root for certificate and hostname verification. |
| OpenSearch | Use a managed domain with a 384-dimensional Lucene HNSW cosine index. The mapping must specify `sentence-transformers/all-MiniLM-L6-v2` in `_meta.embedding_model`. |
| Embeddings | Supply compatible `tokenizer.json` and `model.onnx` files. The encoder must return token-level vectors of width 384. Verify that mean pooling and normalization match the encoder used at ingestion. The [adapter](../runtime/onnx_embed.py) credits its reference implementation. |

Use the Lambda execution role to call the configured model and read the selected OpenSearch index. Provide network access to the database and search service. Explicitly restrict the callers allowed to invoke the function.

## Private settings

- Set `RDS_HOST`, `RDS_DATABASE`, `RDS_USER`, `RDS_PASSWORD` and optionally `RDS_PORT` (default 5432).
- Provide a stable, randomly generated `CONFIRMATION_SIGNING_KEY` of at least 43 characters through a private configuration mechanism. Keep it consistent across Lambda instances.
- Store the corpus selection in `runtime/selected-corpus.json` before packaging. The example below shows the shape. Replace the illustrative values with real metadata for your own indexed documents.
- Keep database credentials, signing material, ingestion reports and traces out of source control.

```json
{
  "index": "policies",
  "region": "us-east-1",
  "domain": "example",
  "endpoint": "https://example.us-east-1.es.amazonaws.com",
  "bucket": "example-documents",
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
  "dimension": 384,
  "document_count": 1,
  "chunk_count": 2,
  "ingestion_ids": ["office-policy"],
  "source_by_ingestion_id": {
    "office-policy": "s3://example-documents/remote-work-policy.pdf"
  },
  "ingestion_report": "ingestion-report.json",
  "ingestion_report_sha256": "replace-with-the-report-file-sha256"
}
```

Each indexed chunk must include `embedding`, `embedding_model`, `ingestion_id`, `source`, `content`, `page_number` and `chunk_number`. The runtime checks the ingestion report hash, matching source IDs and the number of selected chunks. If set, `OPENSEARCH_ENDPOINT` and `OPENSEARCH_INDEX` must agree with the manifest.

## Request flow

Invoke the function through an authenticated caller with an event such as the following.

```json
{
  "question": "How many projects are active?",
  "history": []
}
```

Read the JSON body in the response. The caller can pass the returned history into a follow-up. The graph retains up to three completed turns.

For `NEEDS_CONFIRMATION`, display the proposed SQL and the review reasons to the user. After explicit approval, submit the returned `confirmation` object and unchanged history. The service verifies the signature, context, target and 30-minute expiry, then validates the same query again. A receipt can be replayed until it expires. For single-use approval, add server-side tracking.

## Deployment boundaries

The prototype uses fictional records and policies. The response includes diagnostic state that can contain rows and document excerpts. Logs may also contain questions and account-specific model IDs. Before exposing this through a shared interface, limit access to authorized data, filter the response, and define log redaction and retention rules. The offline demo requires none of these services.
