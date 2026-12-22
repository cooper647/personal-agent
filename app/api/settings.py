from __future__ import annotations

import os

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, require_admin
from app.config import PROJECT_ROOT, get_settings, reload_settings
from app.core.agents import reload_agent_config
from app.core.envfile import update_env_file
from app.schemas import ModelSettingsOut, ModelSettingsUpdate, ModelTestResult
from app.services.runtime import get_gateway, reset_runtime

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _model_out() -> ModelSettingsOut:
    settings = get_settings()
    main = settings.tiers["main"]
    aux = settings.tiers["aux"]
    tool = settings.tiers["tool"]
    return ModelSettingsOut(
        demo_mode=settings.demo_mode,
        demo_mode_raw=settings.demo_mode_raw,
        provider=settings.provider_label,
        base_url=main.base_url,
        model_main=main.model,
        model_aux=aux.model,
        model_tool=tool.model,
        api_key_configured=bool(main.api_key),
    )


@router.get("/model", response_model=ModelSettingsOut)
def read_model_settings(
    current: CurrentUser = Depends(require_admin),
) -> ModelSettingsOut:
    return _model_out()


@router.put("/model", response_model=ModelSettingsOut)
def write_model_settings(
    payload: ModelSettingsUpdate,
    current: CurrentUser = Depends(require_admin),
) -> ModelSettingsOut:
    settings = get_settings()
    updates: dict[str, str] = {
        "AGENT_DEMO_MODE": payload.demo_mode,
        "LLM_BASE_URL": payload.base_url.strip(),
        "LLM_MODEL_MAIN": payload.model_main.strip(),
        "LLM_MODEL_AUX": (payload.model_aux.strip() or payload.model_main.strip()),
        "LLM_MODEL_TOOL": (payload.model_tool.strip() or payload.model_main.strip()),
    }
    api_key = payload.api_key.strip()
    if api_key:
        updates["LLM_API_KEY"] = api_key
    elif settings.tiers["main"].api_key:
        updates["LLM_API_KEY"] = settings.tiers["main"].api_key
    update_env_file(updates, PROJECT_ROOT / ".env")
    for key, value in updates.items():
        os.environ[key] = value
    reload_settings()
    reset_runtime()
    reload_agent_config()
    return _model_out()


@router.post("/model/test", response_model=ModelTestResult)
def test_model(
    current: CurrentUser = Depends(require_admin),
) -> ModelTestResult:
    settings = get_settings()
    if settings.demo_mode:
        return ModelTestResult(
            ok=True,
            mode="demo",
            message="当前是演示模式，Mock 会返回固定响应；填写模型配置并关闭演示模式后可测试真实连接。",
        )
    try:
        response = get_gateway().chat(
            [{"role": "user", "content": "ping"}],
            tier="main",
            agent="连接测试",
            want_json=False,
            max_tokens=20,
            meta={"stage": "chat", "prompt": "ping"},
        )
        return ModelTestResult(
            ok=True,
            mode="real",
            message=f"连接成功：{response.model}（{response.provider}）",
        )
    except Exception as exc:  # noqa: BLE001 - surface the provider error to the admin
        return ModelTestResult(ok=False, mode="real", message=str(exc)[:500])
