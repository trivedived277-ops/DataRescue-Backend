
from fastapi import FastAPI
from src.routers import data

app = FastAPI(
    title="DataRescue API",
    description="Emergency Rescue Management Backend",
    version="1.0.0"
)

app.include_router(data.router)


@app.get("/")
def home():
    return {
        "project": "DataRescue",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
