from fastapi import FastAPI

from app.api.routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Personal Finance Insights API",
        version="0.1.0",
        description="Upload bank statement CSVs and receive cleaned, categorized transactions.",
    )
    app.include_router(router)
    return app


app = create_app()
