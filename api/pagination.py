from dataclasses import dataclass

from fastapi import Query, Response
from sqlalchemy.orm import Query as SAQuery

DEFAULT_LIMIT = 50
MAX_LIMIT = 100
TOTAL_COUNT_HEADER = "X-Total-Count"


@dataclass
class Pagination:
    """Параметры ?skip=&limit= для списков. Подключается через Depends()."""

    skip: int = Query(0, ge=0, description="Сколько записей пропустить")
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Сколько записей вернуть")


def paginate(query: SAQuery, pagination: Pagination, response: Response, order_by) -> list:
    """Возвращает одну страницу, общее количество кладёт в заголовок X-Total-Count.

    Все списки отдают новые записи первыми: order_by — колонка, растущая со временем
    (id), сортировка по ней всегда по убыванию. Направление задано здесь, а не в вызовах,
    чтобы все эндпоинты вели себя одинаково и новый список не мог про это забыть.
    """
    response.headers[TOTAL_COUNT_HEADER] = str(query.count())
    return query.order_by(order_by.desc()).offset(pagination.skip).limit(pagination.limit).all()
