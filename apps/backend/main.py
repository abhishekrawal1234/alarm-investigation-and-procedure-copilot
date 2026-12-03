from fastapi import FastAPI
from apps.backend.routers import assets, alarms, recommendations, calculations, analytics
    
#API's
app = FastAPI(title="Alarm-Investigation-and-Procedure-Guidance")
app.include_router(assets.router)
app.include_router(alarms.router)
app.include_router(recommendations.router)
app.include_router(calculations.router)
app.include_router(analytics.router)
@app.get("/health")


def health_check():
    return {"status": "ok"}



    


