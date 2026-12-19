from fastapi import APIRouter

from app.dependencies import ConfigServiceDep
from app.schemas.config_schema import QueryConfigResponse

config_router =APIRouter(
    prefix="/api/config",
    tags = ["配置管理接口"]
)

@config_router.get(path = "",response_model= QueryConfigResponse,summary = "查询所有配置参数的接口")
def query_config_info(config_service:ConfigServiceDep):
    config = config_service.get_config_info()
    query_config_response = QueryConfigResponse(config= config)
    return query_config_response