from contextlib import contextmanager
from pathlib import Path
from loguru import logger
from engines.contracts.agent_rules import ROLE_KEY
from engines.contracts.settings import get_settings


@contextmanager
def route_logs_by_role(role: ROLE_KEY):
    """根据 Agent 的角色分发日志"""
    handler_id = None  # 统一用 handler_id，和 logger.add 返回值同名
    settings = get_settings()
    LOG_DIR = Path(settings.LOG_DIR)

    with logger.contextualize(role=role):
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            handler_id = logger.add(  # 这里返回的 id 存进 handler_id
                str(LOG_DIR / f"{role}.log"),
                format=(
                    "{time:YYYY-MM-DD HH:mm:ss} | {level} | "
                    "[{extra[role]}] {name} - {message}"
                ),
                level="INFO",
                encoding="utf-8",
                rotation="1 MB",
                # 开启 filter：只有带 role 且等于当前 role 的记录才进这个文件
                filter=lambda record: record["extra"].get("role") == role,
            )
            yield
        finally:
            if handler_id is not None:  # 用同一个变量判断
                logger.remove(handler_id)  # 用同一个变量移除，sink 干净释放