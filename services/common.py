from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId


class ServiceError(Exception):
    """Erro de regra de negócio. A mensagem vai direto para o front (em português)."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def to_object_id(value, label="registro"):
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError):
        raise ServiceError(f"ID de {label} inválido.", 400)


def parse_date(value, field, end_of_day=False):
    """
    Converte string ISO em datetime UTC naive (formato que o PyMongo grava/lê).
    Aceita "2026-11-10" ou "2026-11-10T15:00:00Z".
    Se for só a data e end_of_day=True, vai até 23:59:59.999 daquele dia.
    """
    if value is None or value == "":
        return None

    if not isinstance(value, str):
        raise ServiceError(f"Data inválida em '{field}'.", 400)

    raw = value.strip()

    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise ServiceError(f"Data inválida em '{field}'.", 400)

    if len(raw) == 10 and end_of_day:
        dt = dt.replace(hour=23, minute=59, second=59, microsecond=999000)

    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)

    return dt


def format_date(dt):
    return dt.isoformat() + "Z" if dt else None