from fastapi import FastAPI

app = FastAPI(title="Freelancer Agent API")


@app.get("/health")
def health():
    return {"status": "ok", "service": "freelancer-agent"}