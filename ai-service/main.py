import json
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from detector import detect_textile_defect

app = FastAPI(
    title="PrintTrace AI Inference Service",
    description="OpenCV + PyTorch/Scikit-learn textile print defect detection API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "engine": "python-fastapi-opencv"}


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    params: str = Form("{}"),
):
    try:
        image_bytes = await file.read()
        production_params = json.loads(params) if params else {}
        result = detect_textile_defect(image_bytes, production_params)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
