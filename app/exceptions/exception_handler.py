from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse


def register_exception_handler(app:FastAPI):
    @app.exception_handler(LookupError)
    async def handle_missing_resource(_request:Request,exc:LookupError):
        return JSONResponse(
            status_code=404,
            content ={"detail":str(exc)},
        )

    @app.exception_handler(ValueError)
    async def handle_invalid_input(_request: Request, exc: ValueError) -> JSONResponse:
        """参数、业务校验失败，映射400 Bad Request；配置更新白名单非法会抛出该异常"""
        return JSONResponse(
            status_code=400,
            content={"detail": str(exc)}
        )

    @app.exception_handler(RuntimeError)
    async def handle_state_conflict(_request: Request, exc: RuntimeError) -> JSONResponse:
        """业务状态冲突，例如任务已经完成不允许再次操作，映射409 Conflict"""
        return JSONResponse(
            status_code=409,
            content={"detail": str(exc)}
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        """兜底全局未知异常
        后端loguru记录完整堆栈，方便排错；
        对外返回简短提示，绝对不能把traceback堆栈返回前端。
        """
        logger.exception(f"服务端未捕获异常: {exc}")
        return JSONResponse(
            status_code=500,
            content={"detail": f"服务内部异常：{str(exc)}"}
        )