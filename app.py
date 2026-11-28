import io
import os
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse, Response
from PIL import Image, ImageOps

app = FastAPI(title="DK Private RAW Preview Converter", docs_url=None, redoc_url=None, openapi_url=None)
MAX_BYTES = 120 * 1024 * 1024
ALLOWED = {".arw", ".cr2", ".cr3", ".nef", ".dng", ".raf", ".rw2", ".orf"}


@app.middleware("http")
async def no_index(request: Request, call_next):
    # Private API: tell search engines never to index any response.
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    return response


@app.get("/robots.txt", response_class=PlainTextResponse, include_in_schema=False)
def robots():
    return "User-agent: *\nDisallow: /\n"

@app.get("/health")
def health():
    return {"status": "ok", "converter": "dcraw"}

@app.post("/convert")
async def convert(file: UploadFile = File(...), x_api_key: str | None = Header(default=None)):
    expected = os.getenv("CONVERTER_API_KEY")
    if not expected or not x_api_key:
        raise HTTPException(403, "Not configured or unauthorized")
    import hmac
    if not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(403, "Unauthorized")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(415, "Unsupported RAW extension")
    with tempfile.TemporaryDirectory(prefix="dkraw-") as td:
        raw = Path(td) / ("source" + ext)
        length = 0
        with raw.open("wb") as dest:
            while chunk := await file.read(1024 * 1024):
                length += len(chunk)
                if length > MAX_BYTES:
                    raise HTTPException(413, "File exceeds 120 MB")
                dest.write(chunk)
        # Embedded JPEG extraction first, full RAW conversion as fallback.
        result = subprocess.run(["dcraw", "-e", "-c", str(raw)], capture_output=True, timeout=45)
        if result.returncode == 0 and result.stdout.startswith(b"\xff\xd8"):
            image_bytes = result.stdout
        else:
            decoded = subprocess.run(["dcraw", "-w", "-h", "-c", str(raw)], capture_output=True, timeout=90)
            if decoded.returncode != 0 or not decoded.stdout.startswith((b"P6", b"P5")):
                raise HTTPException(422, "RAW file could not be decoded")
            image_bytes = decoded.stdout
        try:
            with Image.open(io.BytesIO(image_bytes)) as im:
                image = ImageOps.exif_transpose(im)
                image.thumbnail((960, 720))
                if image.mode != "RGB":
                    image = image.convert("RGB")
                out = io.BytesIO()
                image.save(out, format="JPEG", quality=78, optimize=True)
        except Exception:
            raise HTTPException(422, "Failed to render image preview")
        return Response(out.getvalue(), media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})
