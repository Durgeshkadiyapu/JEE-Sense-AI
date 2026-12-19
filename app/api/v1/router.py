from fastapi import APIRouter
from app.api.v1.endpoints import questions, search, analytics, mock, agent

api_router = APIRouter()

api_router.include_router(questions.router, prefix="/questions", tags=["Questions Explorer"])
api_router.include_router(search.router, prefix="/search", tags=["Hybrid Retrieval"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Importance & Analytics"])
api_router.include_router(mock.router, prefix="/mock", tags=["Mock Test Simulator"])
api_router.include_router(agent.router, prefix="/agent", tags=["LangGraph Autonomous Agent"])
