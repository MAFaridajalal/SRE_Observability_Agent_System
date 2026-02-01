import os
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

app = FastAPI(title="Frontend Server")

# Get the directory where this script is located
FRONTEND_DIR = os.path.dirname(os.path.abspath(__file__))

# Orchestrator URL - uses K8s service DNS when in cluster
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator-svc:8000")


@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "frontend"}


@app.get("/agents")
async def get_agents():
    """Proxy to orchestrator /agents endpoint"""
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(f"{ORCHESTRATOR_URL}/agents")
            return JSONResponse(content=response.json(), status_code=response.status_code)
        except Exception as e:
            return JSONResponse(content={"error": str(e)}, status_code=500)


@app.post("/chat")
async def chat(request: Request):
    """Proxy to orchestrator /chat endpoint"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            body = await request.json()
            response = await client.post(f"{ORCHESTRATOR_URL}/chat", json=body)
            return JSONResponse(content=response.json(), status_code=response.status_code)
        except Exception as e:
            return JSONResponse(content={"error": str(e)}, status_code=500)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3001)
