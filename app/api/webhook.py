import hashlib
import hmac
import json
import os

from fastapi import APIRouter, Request

from app.services.pr_service import handle_webhook_event
from app.utils.logger import get_logger

from dotenv import load_dotenv
load_dotenv()

router = APIRouter()
logger = get_logger(__name__)

def verify_signature(payload_body: bytes, signature_header: str, secret: str) -> bool:
    if not signature_header or not secret:
        return False

    if not signature_header.startswith("sha256="):
        return False

    received_signature = signature_header.split("sha256=")[1]

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        payload_body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected_signature, received_signature)

@router.get("/")
def root():
    return {"message": "TestSense is running"}


@router.post("/webhook")
async def github_webhook(request: Request):
    try:
        raw_body = await request.body()
        signature = request.headers.get("X-Hub-Signature-256")
        secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
        logger.info("Signature header: %s", request.headers.get("X-Hub-Signature-256"))
        logger.info("Secret loaded: %s", bool(os.getenv("GITHUB_WEBHOOK_SECRET")))

        if not verify_signature(raw_body, signature, secret):
            logger.warning("Webhook signature verification failed")
            return {"status": "invalid signature"}

        payload = json.loads(raw_body.decode("utf-8"))
        return handle_webhook_event(payload, request.headers)
    except Exception as e:
        logger.error("Webhook processing failed: %s", str(e))
        return {"status": "error"}
