#!/usr/bin/env python3
"""
Test script to simulate VAPI webhooks locally
Run this to test your server without making actual calls
"""

import requests
import json

# Your local server URL
SERVER_URL = "http://localhost:8000"

# Sample VAPI webhook payload for a missed call
# This simulates what VAPI would send when a call is missed
missed_call_webhook = {
    "message": {
        "type": "end-of-call-report",
        "call": {
            "id": "test-call-123",
            "status": "no-answer",
            "endedReason": "customer-did-not-answer",
            "customer": {
                "number": "+15555551234"
            },
            "startedAt": "2024-01-15T10:30:00Z",
            "endedAt": "2024-01-15T10:30:30Z"
        }
    }
}

# Sample webhook for a completed call (should NOT trigger callback)
completed_call_webhook = {
    "message": {
        "type": "end-of-call-report",
        "call": {
            "id": "test-call-456",
            "status": "completed",
            "endedReason": "assistant-ended-call",
            "customer": {
                "number": "+15555559999"
            },
            "startedAt": "2024-01-15T10:30:00Z",
            "endedAt": "2024-01-15T10:35:00Z"
        }
    }
}


def test_health():
    """Test the health endpoint"""
    print("\n" + "="*60)
    print("Testing Health Endpoint")
    print("="*60)
    
    try:
        response = requests.get(f"{SERVER_URL}/health")
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")


def test_missed_call():
    """Test webhook with a missed call (should trigger callback)"""
    print("\n" + "="*60)
    print("Testing Missed Call Webhook")
    print("="*60)
    
    try:
        response = requests.post(
            f"{SERVER_URL}/webhook/vapi",
            json=missed_call_webhook
        )
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        
        if response.status_code == 200:
            result = response.json()
            if result.get("action") == "callback_triggered":
                print("\n✅ SUCCESS: Callback was triggered!")
            else:
                print(f"\n⚠️  Response: {result.get('status')} - {result.get('reason', 'N/A')}")
        else:
            print(f"\n❌ FAILED: Status {response.status_code}")
            
    except Exception as e:
        print(f"Error: {e}")


def test_completed_call():
    """Test webhook with a completed call (should NOT trigger callback)"""
    print("\n" + "="*60)
    print("Testing Completed Call Webhook")
    print("="*60)
    
    try:
        response = requests.post(
            f"{SERVER_URL}/webhook/vapi",
            json=completed_call_webhook
        )
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
        
        if response.status_code == 200:
            result = response.json()
            if result.get("action") == "no_callback_needed":
                print("\n✅ SUCCESS: Correctly ignored completed call")
            else:
                print(f"\n⚠️  Unexpected action: {result.get('action')}")
        else:
            print(f"\n❌ FAILED: Status {response.status_code}")
            
    except Exception as e:
        print(f"Error: {e}")


def test_debug_endpoint():
    """Test the debug endpoint to see what data is received"""
    print("\n" + "="*60)
    print("Testing Debug Endpoint")
    print("="*60)
    
    try:
        response = requests.post(
            f"{SERVER_URL}/webhook/vapi/test",
            json=missed_call_webhook
        )
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║         VAPI Callback Server Test Suite                 ║
    ╚══════════════════════════════════════════════════════════╝
    
    Make sure your server is running first:
    python vapi_callback_server.py
    
    Note: These tests will attempt to trigger actual callbacks
    via VAPI API if your environment variables are configured.
    """)
    
    # Run all tests
    test_health()
    test_debug_endpoint()
    test_completed_call()
    test_missed_call()
    
    print("\n" + "="*60)
    print("Tests Complete!")
    print("="*60)
    print("\nCheck your server logs for detailed information.")
    print("If callbacks aren't triggering, verify your .env variables.\n")
