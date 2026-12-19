from fastapi import FastAPI

from app.exceptions.exception_handler import register_exception_handler
from app.routers.rest.config_router import config_router

app = FastAPI(
    title="舆情分析系统",
    description="双路检索舆情分析系统",
    version ="1.0"
)

register_exception_handler(app=app)
app.include_router(router = config_router)
