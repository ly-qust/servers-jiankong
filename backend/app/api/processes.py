from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import Authenticated
from app.collector.processes import PROCESS_SORT_FIELDS, collect_processes
from app.schemas import ProcessListResponse

router = APIRouter(tags=["processes"])


@router.get("/processes", response_model=ProcessListResponse)
async def processes(
    _: Authenticated,
    search: str = Query(default="", max_length=128),
    sort_by: str = Query(default="cpu_percent"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> ProcessListResponse:
    if sort_by not in PROCESS_SORT_FIELDS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "INVALID_SORT", "message": "不支持的排序字段"},
        )
    result = await asyncio.to_thread(
        collect_processes,
        search,
        sort_by,
        sort_order,
        page,
        page_size,
    )
    return ProcessListResponse.model_validate(result)
