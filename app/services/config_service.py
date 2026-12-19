from typing import Any

from dotenv import set_key

from engines.contracts.settings import get_settings, ENV_FILE, reload_settings

ALLOWED_CONFIG_KEYS = [
    "DB_HOST", "DB_PORT", "DB_USER", "DB_NAME",
    "INSIGHT_ENGINE_API_KEY", "INSIGHT_ENGINE_BASE_URL", "INSIGHT_ENGINE_MODEL_NAME", "INSIGHT_ENGINE_MODEL_PROVIDER",
    "MEDIA_ENGINE_API_KEY", "MEDIA_ENGINE_BASE_URL", "MEDIA_ENGINE_MODEL_NAME", "MEDIA_ENGINE_MODEL_PROVIDER",
    "REPORT_ENGINE_API_KEY", "REPORT_ENGINE_BASE_URL", "REPORT_ENGINE_MODEL_NAME", "REPORT_ENGINE_MODEL_PROVIDER",
    "HOST_API_KEY", "HOST_BASE_URL", "HOST_MODEL_NAME", "HOST_MODEL_PROVIDER",
    "SEARCH_SWITCH", "TAVILY_API_KEY",
    "ANSPIRE_API_KEY", "ANSPIRE_BASE_URL"
]

def _mark_secret(value: str) -> str:
  if not value:
        return ""
  return f"****{value[-4:]}"

class ConfigService:
    def get_config_info(self) -> dict[str,Any]:
        config: dict[str, Any] = {}
        # 1. 获取settings对象 [.env配置信息 ]
        settings = get_settings()
        # 2. 缓存白名单 -> key -> 对象的属性名
        for key in ALLOWED_CONFIG_KEYS:
            # 3. 属性名 -> 对象的属性值
            # getattr(x, 'y') is equivalent to x.y
            value = getattr(settings, key)
            #   name="account"  user.name
            #  value = settings.key  # .key -> 字面意思 读取 key的属性!  key对应值的属性\
            # 4. 没有读取到 None -> ""
            value = value or ''  # None -> ''

            # 5. 如果key是api_key脱敏 value
            if key.endswith("_API_KEY"):
                value = _mark_secret(value)
            # 6. 存储到一个config字典
            config[key] = value
        # 7. 返回字典
        # return QueryConfigResponse(config = config)
        return config
    def update_config_info(self, config_info: dict[str, Any]):
        """
        更新配置信息,更新白名单范围范围内的!
        :param config_info:
        :return:
        """
        # 1. 传入config_info做下key的清洗,必须是白名单内的key [字典推导式] ->  更新 key : value
        valid_config_dict = {
            k : v  for k , v in  config_info.items()
            if k in ALLOWED_CONFIG_KEYS
        }
        # 2. 非空判断, 为空抛出异常!
        if not valid_config_dict:
            raise ValueError("本次要更新数据为空!")
        # 3. 循环获取要更新key : value进行 .env文件修改
        for key , value in  valid_config_dict.items():
            # from dotenv import set_key 修改.env配置文件  env配置文件的位置   key  value
            # key = "123456"  .env  key = value <- 不加 "" <- quote_mode="never"
            set_key(dotenv_path=ENV_FILE,key_to_set=key,value_to_set=str(value),quote_mode="never")

        # 4. 清空settings对象缓存
        reload_settings()
