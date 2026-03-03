import hmac
import hashlib
import logging
from fastapi import FastAPI, Request, HTTPException, Header, BackgroundTasks
from app.config import settings
from app.review_orchestrator import process_pr_review

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI(title="PR Review Agent")

def verify_signature(payload_body: bytes, signature_header: str) -> bool:
    if not signature_header:
        logger.error("No signature header provided by GitHub.")
        return False
    hash_object = hmac.new(
        settings.GITHUB_WEBHOOK_SECRET.encode('utf-8'),
        msg=payload_body,
        digestmod=hashlib.sha256
    )
    expected_signature = "sha256=" + hash_object.hexdigest()
    logger.info(f"Expected signature: {expected_signature}")
    logger.info(f"Received signature: {signature_header}")
    return hmac.compare_digest(expected_signature, signature_header)

@app.post("/webhook")
async def webhook(request: Request, background_tasks: BackgroundTasks, x_hub_signature_256: str = Header(None)):
    payload_body = await request.body()
    
    # Webhook signature verification
    if settings.GITHUB_WEBHOOK_SECRET and not verify_signature(payload_body, x_hub_signature_256):
        logger.warning("Invalid webhook signature received.")
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    
    # We only care about pull requests
    if "pull_request" not in payload:
        return {"status": "ignored", "reason": "Not a pull_request event"}

    action = payload.get("action")
    if action not in ["opened", "synchronize"]:
        return {"status": "ignored", "reason": f"Action '{action}' is not supported"}

    pr_metadata = payload.get("pull_request", {})
    repo_metadata = payload.get("repository", {})
    
    repo_full_name = repo_metadata.get("full_name")
    pr_number = pr_metadata.get("number")
    
    logger.info(f"Received PR review request for {repo_full_name}#{pr_number}")
    
    # Pass to background process
    background_tasks.add_task(process_pr_review, repo_full_name, pr_number)
    
    return {"status": "accepted", "message": f"Review queued for {repo_full_name}#{pr_number}"}
