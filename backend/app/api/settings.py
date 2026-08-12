from fastapi import APIRouter

from app.api.dependencies import Authenticated, CsrfProtected, Metrics
from app.schemas import RuntimeSettingsResponse, RuntimeSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=RuntimeSettingsResponse)
def settings(_: Authenticated, metrics: Metrics) -> RuntimeSettingsResponse:
    return metrics.runtime_settings()


@router.put("", response_model=RuntimeSettingsResponse)
def update_settings(
    payload: RuntimeSettingsUpdate,
    _: CsrfProtected,
    metrics: Metrics,
) -> RuntimeSettingsResponse:
    return metrics.update_runtime_settings(payload)
