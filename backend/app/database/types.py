import json
from typing import Any, Optional, Sequence

from sqlalchemy.types import Text, TypeDecorator

try:
    from pgvector.sqlalchemy import Vector as PgVector
except ImportError:
    PgVector = None


class VectorType(TypeDecorator):
    """
    Cross-database vector column type.
    Uses native pgvector.sqlalchemy.Vector(dim) on PostgreSQL and JSON-encoded
    float arrays on SQLite/other dialects so development & tests work seamlessly.
    """

    impl = Text
    cache_ok = True

    def __init__(self, dim: int = 512):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and PgVector is not None:
            return dialect.type_descriptor(PgVector(self.dim))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: Optional[Sequence[float]], dialect) -> Any:
        if value is None:
            return None
        vec = [float(x) for x in value]
        if dialect.name == "postgresql" and PgVector is not None:
            return vec
        return json.dumps(vec)

    def process_result_value(self, value: Any, dialect) -> Optional[list[float]]:
        if value is None:
            return None
        if isinstance(value, str):
            return [float(x) for x in json.loads(value)]
        return [float(x) for x in value]
