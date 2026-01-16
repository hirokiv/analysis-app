from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.config import get_settings
from .routers import data, model, predict

settings = get_settings()

app = FastAPI(
    title="Linear Regression Demo API",
    version="1.0.0",
    description="Machine Learning Demo API with Linear Regression",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ルーター登録
app.include_router(data.router)
app.include_router(model.router)
app.include_router(predict.router)


@app.get("/")
async def root():
    return {"message": "Linear Regression Demo API is running"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
