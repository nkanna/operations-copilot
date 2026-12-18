"""Build the instrumented graph without making service calls at import time."""
from tokenomics_logger import build_logged_orchestrator

orchestrator = build_logged_orchestrator()
