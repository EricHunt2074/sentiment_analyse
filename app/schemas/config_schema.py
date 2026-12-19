from typing import Any

from pydantic import BaseModel, Field, RootModel, field_validator, ConfigDict


# 动作 / 业务 / 请求 Request | 响应 Response
class UpdateConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status : str

# class QueryConfigItemResponse(BaseModel):

#  继承 RootModel -> root -> dict -> 动态接收了!
class UpdateConfigRequest(RootModel[dict[str,Any]]):

    # root : dict[str,Any]
    @field_validator("root")
    @classmethod  # field_validator 必须添加类方法! 这时候还没有对象!  校验  = 前置校验
    def not_empty(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not value:
            raise ValueError("配置更新请求体不能为空!")
        return value

# RootModel ->  [ 动态参数 -> dict ]  -> root 属性
# BaseModel -> root -> 找不到任何属性


# {
#   config : {key:value,key:value}
# }

class QueryConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    # config : 自定义对象类型 = field(default_factory = lambda _ : x) [rag]
    config : dict = Field(default_factory=dict , description= "响应的查询结果! 没有给与空字典!")


#  list dict str ->  json字符串  自定义类型(BaseModel) -> json字符串
#  set -> json字符串?????

