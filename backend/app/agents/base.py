import time
from typing import Callable, TypeVar

from sqlalchemy.orm import Session

from app.models import AgentLog

T = TypeVar("T")


def log_agent_execution(
    db: Session,
    agent_name: str,
    action: str,
    input_reference: str,
    fn: Callable[[], T],
) -> T:
    start = time.perf_counter()
    status = "success"
    summary = ""
    try:
        result = fn()
        summary = str(result)[:900] if result is not None else "completed"
        return result
    except Exception as exc:
        status = "failed"
        summary = f"Error: {exc}"[:900]
        raise
    finally:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        try:
            entry = AgentLog(
                agent_name=agent_name,
                action=action,
                input_reference=input_reference,
                output_summary=summary,
                execution_status=status,
                execution_time_ms=elapsed_ms,
            )
            db.add(entry)
            db.commit()
        except Exception:
            db.rollback()
