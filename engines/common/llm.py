# engines/common/llm.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, TypeVar

from langchain.chat_models import init_chat_model
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage
from pydantic import BaseModel

from engines.common.retrier import with_retry
from engines.contracts.agent_rules import ROLE_KEY, ROLE_INFOS, RoleInfo
from engines.contracts.settings import get_settings

# 泛型约束：结构化输出的返回对象必须继承自Pydantic BaseModel
T = TypeVar("T", bound=BaseModel)


@dataclass(slots=True, frozen=True)
class LLMClient:
    """
    LLMClient：大模型客户端参数载体 + 调用工具
    frozen=True：实例属性不可修改，实例是只读对象，避免运行中参数被意外篡改
    slots=True：优化对象内存占用
    """
    model_name: str
    model_provider_name: str
    api_key: str
    base_url: str

    @classmethod
    def from_role(cls, role: ROLE_KEY) -> LLMClient:
        """
        类方法：根据业务角色role，构建对应角色的LLMClient实例
        :param role: 角色标识，支持 insight / media / host / report
        :return: LLMClient 只读客户端实例
        """
        # 1.根据role获取agent的元数据  RoleInfo
        role_info : RoleInfo = ROLE_INFOS[role]
        # 2.获取配置文件对象settings
        settings = get_settings()
        # 3.获取当前角色具体的四个参数
        api_key =  getattr(settings,role_info.confix_prefix +"_API_KEY")
        base_url =  getattr(settings,role_info.confix_prefix +"_BASE_URL")
        model_name=  getattr(settings,role_info.confix_prefix +"_MODEL_NAME")
        model_provider =  getattr(settings,role_info.confix_prefix +"_MODEL_PROVIDER")
        # 4.创建对象即可
        return cls(
            model_name=model_name,
            model_provider_name=model_provider,
            api_key=api_key,
            base_url=base_url
        )


    def _build_chat_model(self, is_structured: bool):
        """
        内部工具方法：构建LangChain ChatModel实例
        :param is_structured: True=后续要做结构化输出；False=普通文本输出
        :return: langchain BaseChatModel实例

        厂商兼容坑点：
        Kimi‑k2.6 /k2.5 默认开启思考模式，模型会先输出一段 reasoning_content（思考推理文本），再输出真正的回答内容。
        当你使用 response_format=json_schema 结构化输出时：
        模型会把思考过程混入输出，导致返回的 JSON 被破坏、解析失败；
        关闭 thinking.type:disabled，模型就不会输出推理片段，只输出干净 JSON，适配结构化解析。
        """
        # 结构化输出 -> 需要关闭 思考模式 -> 思考 + {} 混到一起 -> 目标对象
        kwargs: dict[str, Any] = {}

        model_name =  self.model_name.lower()

        if is_structured and ("kimi" in model_name or "moonshot" in model_name):
            # 结构化输出场景，针对Kimi/Moonshot关闭思考模式，避免思考文本污染JSON结果
            kwargs['extra_body'] = {    # extra_body  langchain决定的! 放 非openai标准的参数    model_kwargs = openai标准
                "thinking": {   # kimi
                    "type": "disabled"
                }
            }

        model = init_chat_model(
            model=self.model_name,
            model_provider=self.model_provider_name,
            base_url = self.base_url,
            api_key = self.api_key,
            **kwargs
        )

        return model

    def _build_input(self, system_prompt: str, user_prompt: str) -> list[BaseMessage]:
        """
        内部工具方法：统一组装LangChain消息列表
        固定格式：SystemMessage(系统提示) + HumanMessage(用户业务输入)
        :param system_prompt: 系统角色提示词
        :param user_prompt: 用户侧业务输入prompt
        :return: langchain消息对象列表，直接可以传给模型调用
        """
        return [
            HumanMessage(content=user_prompt),
            SystemMessage(content=system_prompt)
        ]

    @with_retry
    async def generate_text(self,
                            system_prompt: str,
                            user_prompt: str) -> str:
        """
        普通文本生成接口：流式astream调用，把分片chunk文本拼接成完整字符串返回
        适用场景：不需要严格结构化，自由文本输出（例如普通摘要、叙述类文本）
        :param system_prompt: 系统提示词
        :param user_prompt: 用户业务输入
        :return: 完整拼接后的模型输出文本字符串
        """
        # 1. 封装message
        messages = self._build_input(system_prompt = system_prompt,user_prompt=user_prompt)
        # 2. 执行模型  ainvoke / astream
        model = self._build_chat_model(is_structured=False)
        response = await model.ainvoke(messages)
        # 3. 获取文本结果
        content = response.content
        return content

    @with_retry
    async def generate_object(self,
                              system_prompt: str,
                              user_prompt: str,
                              object_model: type[T]
                              ) -> T:
        """
        结构化输出接口：返回Pydantic校验后的结构化对象
        适用场景：需要强约束返回字段、类型；证据抽取、维度章节输出、Host研判结果等业务场景。

        模型结构化输出:
          1. 输出dict   [靠提示词 +  JsonOutputParse ] -> 不稳妥
             提示词添加数据示例  模型哥 请给我输出 {{"name" : "x" , "age" : 18}}
             执行对应提示词
             解析 JsonOutputParse -> dict
             dict -> 对象...
          2. 输出对象
             设计要输出的结构对象   class User: name , age
             创建结构化输出器,并且指定输出对象类型和method方式
             调用结构化输出器,进行对象返回即可


        三种结构化模式选型说明：
        1. method="json_schema"： 约束最严格  [支持面最窄]
               模型本身的api参数 -> 模型有参数位置可以设置 -> 返回的数据结构 -> 模型会优先处理

        2. method="function_calling"： 约束第二严格   [几乎所有的模型都支持]
                指定输出的类型 -> 伪装成一个 tool 工具 ->  @tool def xxx(name:str,age:int)
                   |
                  诱导
                   |
                  模型 -> 调用工具 ->  name  age  -> name age -> dict -> 对象
        3. method="json_mode"：约束第三严格  很大概率不会给你返回你想要的结构 [底层 输出dict]   [支持力度最广! 所有模型厂商都支持! ]
            指定输出的类型 -> json字符串 -> 拼接到提示词
                 |
               模型 -> 不是不听话 -> 多说  "我给你弄好了啊! 小哥!  给你 哈哈! {name:x,age:18} 嘿嘿! "
                 |
               json字符串
                 |
                dict -> 对象

        :param system_prompt: 系统提示词
        :param user_prompt: 用户业务输入
        :param object_model: 需要输出的Pydantic模型类
        :return: 已经完成Pydantic校验的结构化模型实例
        :raises ValueError: 模型返回None时抛出业务异常，交给上层全局异常处理器处理
        """
        # 1. 封装提示词
        messages = self._build_input(system_prompt=system_prompt, user_prompt=user_prompt)
        # 2. 获取模型 (结构化输出)
        model = self._build_chat_model(is_structured=True)
        # 3. 准备实体类
        # 4. 创建结构化输出器(输出的类型和method方式)
        structured_output = model.with_structured_output(
            schema=object_model,  # 输出的目标对象类型
            method="function_calling", # 输出类型结构的方法 json_mode / function_calling / json_schema
        )
        # 5. 执行输出获取结构化对象
        obj : T = await structured_output.ainvoke(messages)
        # 6. 返回即可
        return obj



# ====【测试Demo：仅本地调试使用，业务运行不调用】=========
# 自定义Pydantic返回模型，HOST agent场景：主机信息分析结果，仅用于本地验证LLMClient结构化能力
class HostAnalyzeResult(BaseModel):
    host_name: str
    os_type: str
    cpu_core: int
    memory_gb: float
    risk_level: str  # low / medium / high
    suggest_actions: list[str]


async def host_agent_llm():
    """本地调试测试用例：验证普通文本生成 + 结构化对象生成两条链路是否正常工作"""
    # 使用HOST角色构建LLMClient
    client = LLMClient.from_role(role="host")

    print(f"加载HOST角色模型: {client.model_name}")

    # 1. 测试普通文本生成
    print("\n===== 测试 generate_text 文本输出 =====")
    text_resp = await client.generate_text(
        system_prompt="你是主机运维助手，简短回答问题",
        user_prompt="简单描述Linux系统特点"
    )
    print(f"文本返回:\n{text_resp}")

    # 2. 测试结构化对象输出 generate_object
    print("\n===== 测试 generate_object 结构化输出 =====")
    obj_resp: HostAnalyzeResult = await client.generate_object(
        system_prompt="你是主机安全分析专家，按照给定结构输出主机分析结果",
        user_prompt="分析一台Linux服务器：8核CPU，16G内存，存在弱密码风险",
        object_model=HostAnalyzeResult
    )

    print("结构化对象返回：")
    print(f"主机名: {obj_resp.host_name}")
    print(f"系统: {obj_resp.os_type}")
    print(f"CPU核心: {obj_resp.cpu_core}")
    print(f"内存GB: {obj_resp.memory_gb}")
    print(f"风险等级: {obj_resp.risk_level}")
    print(f"建议操作: {obj_resp.suggest_actions}")
    # 可以直接转字典
    print(f"\n完整dict: {obj_resp.model_dump()}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(host_agent_llm())
# ====================== 测试代码 END ======================