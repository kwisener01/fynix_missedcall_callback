"""
VAPI Callback Automation Server
Handles missed call webhooks from VAPI and triggers immediate callbacks
"""

import os
import logging
from datetime import datetime
from typing import Dict, Any
import requests
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
import uvicorn

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="VAPI Callback Server")

# Environment variables
VAPI_API_KEY = os.getenv("VAPI_API_KEY", "")
VAPI_PHONE_NUMBER_ID = os.getenv("VAPI_PHONE_NUMBER_ID", "")
VAPI_CALLBACK_ASSISTANT_ID = os.getenv("VAPI_CALLBACK_ASSISTANT_ID", "")
VAPI_API_URL = "https://api.vapi.ai/call/phone"

# Track callback attempts to prevent spam (simple in-memory store)
# In production, use Redis or a database
callback_attempts = {}
MAX_CALLBACK_ATTEMPTS = 3


class VAPIWebhook(BaseModel):
    """VAPI webhook payload model"""
    message: Dict[str, Any]


def should_trigger_callback(call_data: Dict[str, Any]) -> bool:
    """
    Determine if we should trigger a callback based on call status
    
    Args:
        call_data: The call data from VAPI webhook
        
    Returns:
        bool: True if callback should be triggered
    """
    # Check for missed call statuses
    status = call_data.get("status", "").lower()
    ended_reason = call_data.get("endedReason", "").lower()
    
    missed_statuses = ["no-answer", "busy", "failed", "no_answer"]
    missed_reasons = ["no-answer", "busy", "customer-did-not-answer"]
    
    is_missed = (
        status in missed_statuses or 
        ended_reason in missed_reasons or
        "no answer" in status or
        "no answer" in ended_reason
    )
    
    logger.info(f"Call status: {status}, ended_reason: {ended_reason}, is_missed: {is_missed}")
    return is_missed


def get_customer_phone(call_data: Dict[str, Any]) -> str:
    """
    Extract customer phone number from call data
    
    Args:
        call_data: The call data from VAPI webhook
        
    Returns:
        str: Customer phone number or empty string
    """
    # Try various possible locations for the phone number
    customer = call_data.get("customer", {})
    
    # Common locations for phone number
    phone = (
        customer.get("number") or 
        customer.get("phoneNumber") or
        call_data.get("customerPhoneNumber") or
        call_data.get("from") or
        ""
    )
    
    logger.info(f"Extracted phone number: {phone}")
    return phone


def check_callback_limit(phone_number: str) -> bool:
    """
    Check if we've already attempted too many callbacks to this number
    
    Args:
        phone_number: The phone number to check
        
    Returns:
        bool: True if we can still attempt callback
    """
    attempts = callback_attempts.get(phone_number, 0)
    
    if attempts >= MAX_CALLBACK_ATTEMPTS:
        logger.warning(f"Max callback attempts ({MAX_CALLBACK_ATTEMPTS}) reached for {phone_number}")
        return False
    
    return True


def increment_callback_attempt(phone_number: str):
    """Track callback attempt for a phone number"""
    callback_attempts[phone_number] = callback_attempts.get(phone_number, 0) + 1
    logger.info(f"Callback attempt {callback_attempts[phone_number]} for {phone_number}")


def trigger_vapi_callback(phone_number: str) -> bool:
    """
    Trigger a VAPI outbound call to the customer
    
    Args:
        phone_number: The customer's phone number
        
    Returns:
        bool: True if callback was triggered successfully
    """
    if not all([VAPI_API_KEY, VAPI_PHONE_NUMBER_ID, VAPI_CALLBACK_ASSISTANT_ID]):
        logger.error("Missing required VAPI configuration")
        return False
    
    headers = {
        "Authorization": f"Bearer {VAPI_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "phoneNumberId": VAPI_PHONE_NUMBER_ID,
        "assistantId": VAPI_CALLBACK_ASSISTANT_ID,
        "customer": {
            "number": phone_number
        }
    }
    
    try:
        logger.info(f"Triggering callback to {phone_number}")
        response = requests.post(
            VAPI_API_URL,
            json=payload,
            headers=headers,
            timeout=10
        )
        
        if response.status_code in [200, 201]:
            logger.info(f"Callback triggered successfully: {response.json()}")
            return True
        else:
            logger.error(f"Failed to trigger callback: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"Error triggering callback: {str(e)}")
        return False


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "VAPI Callback Server",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health")
async def health():
    """Detailed health check"""
    config_status = {
        "vapi_api_key_set": bool(VAPI_API_KEY),
        "phone_number_id_set": bool(VAPI_PHONE_NUMBER_ID),
        "callback_assistant_id_set": bool(VAPI_CALLBACK_ASSISTANT_ID)
    }
    
    return {
        "status": "healthy",
        "configuration": config_status,
        "active_callbacks": len(callback_attempts)
    }


@app.post("/webhook/vapi")
async def vapi_webhook(request: Request):
    """
    Main webhook endpoint for VAPI callbacks
    
    Receives VAPI webhook, checks if it's a missed call,
    and triggers an immediate callback
    """
    try:
        # Get the raw webhook data
        webhook_data = await request.json()
        logger.info(f"Received webhook: {webhook_data}")
        
        # VAPI sends data in a 'message' object
        message = webhook_data.get("message", webhook_data)
        
        # Check if this is a call.ended event
        event_type = message.get("type", "")
        if event_type != "end-of-call-report":
            logger.info(f"Ignoring event type: {event_type}")
            return {"status": "ignored", "reason": "not an end-of-call event"}
        
        # Extract call data
        call_data = message.get("call", message)
        
        # Check if this was a missed call
        if not should_trigger_callback(call_data):
            logger.info("Call was not missed, no callback needed")
            return {"status": "success", "action": "no_callback_needed"}
        
        # Get customer phone number
        phone_number = get_customer_phone(call_data)
        if not phone_number:
            logger.error("No phone number found in webhook data")
            return {"status": "error", "reason": "no_phone_number"}
        
        # Check callback attempt limit
        if not check_callback_limit(phone_number):
            return {
                "status": "skipped", 
                "reason": "max_attempts_reached",
                "phone": phone_number
            }
        
        # Trigger the callback
        success = trigger_vapi_callback(phone_number)
        
        if success:
            increment_callback_attempt(phone_number)
            return {
                "status": "success",
                "action": "callback_triggered",
                "phone": phone_number
            }
        else:
            return {
                "status": "error",
                "action": "callback_failed",
                "phone": phone_number
            }
            
    except Exception as e:
        logger.error(f"Error processing webhook: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/webhook/vapi/test")
async def test_webhook(request: Request):
    """
    Test endpoint to see what data VAPI is sending
    Use this to debug webhook payloads
    """
    webhook_data = await request.json()
    logger.info(f"TEST WEBHOOK DATA: {webhook_data}")
    
    return {
        "status": "received",
        "data": webhook_data,
        "message": "Check server logs for full payload"
    }


if __name__ == "__main__":
    # Run the server
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(
        "vapi_callback_server:app",
        host="0.0.0.0",
        port=port,
        reload=True
    )
