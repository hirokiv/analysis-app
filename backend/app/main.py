from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.config import get_settings
from .routers import datasets, ml_models

settings = get_settings()

app = FastAPI(
    title="ML Demo API",
    version="2.0.0",
    description="Machine Learning Demo API - Dataset & Model Management",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ルーター登録
app.include_router(datasets.router)
app.include_router(ml_models.router)


@app.get("/")
async def root():
    return {"message": "Linear Regression Demo API is running"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
