# VAPI Callback Automation Server

A Python FastAPI webhook server that automatically calls back leads who miss your VAPI calls.

## Features

- ✅ Receives VAPI webhooks for missed calls
- ✅ Automatically triggers immediate callbacks
- ✅ Prevents callback spam (max 3 attempts per number)
- ✅ Detailed logging for debugging
- ✅ Health check endpoints
- ✅ Test endpoint for debugging webhooks

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Edit `.env` with your VAPI credentials:

```env
VAPI_API_KEY=your_actual_vapi_api_key
VAPI_PHONE_NUMBER_ID=39140227-e8ce-4a19-a053-884362930c6e
VAPI_CALLBACK_ASSISTANT_ID=37167a32-6ab0-479c-af23-40507134fd61
PORT=8000
```

### 3. Get Your VAPI Credentials

**API Key:**
- Go to VAPI Dashboard → Settings → API Keys
- Copy your Private API Key

**Phone Number ID:**
- Go to VAPI Dashboard → Phone Numbers
- Click on your phone number
- Copy the ID from the URL or phone number details

**Assistant ID:**
- Go to VAPI Dashboard → Assistants
- Create or select your callback assistant
- Copy the Assistant ID

### 4. Run Locally

```bash
python vapi_callback_server.py
```

Server will start on `http://localhost:8000`

### 5. Test the Server

```bash
# Health check
curl http://localhost:8000/health

# Test webhook (to see what data VAPI sends)
curl -X POST http://localhost:8000/webhook/vapi/test \
  -H "Content-Type: application/json" \
  -d '{"test": "data"}'
```

## Deployment Options

### Option 1: Railway (Recommended - Free Tier Available)

1. Install Railway CLI:
```bash
npm install -g @railway/cli
```

2. Login and deploy:
```bash
railway login
railway init
railway up
```

3. Set environment variables in Railway dashboard
4. Copy your Railway URL (e.g., `https://your-app.railway.app`)

### Option 2: Render (Free Tier)

1. Create account at render.com
2. New → Web Service
3. Connect your GitHub repo
4. Build Command: `pip install -r requirements.txt`
5. Start Command: `uvicorn vapi_callback_server:app --host 0.0.0.0 --port $PORT`
6. Add environment variables in Render dashboard
7. Copy your Render URL

### Option 3: Fly.io (Free Tier)

1. Install Fly CLI:
```bash
curl -L https://fly.io/install.sh | sh
```

2. Create app:
```bash
fly launch
```

3. Set secrets:
```bash
fly secrets set VAPI_API_KEY=your_key
fly secrets set VAPI_PHONE_NUMBER_ID=your_id
fly secrets set VAPI_CALLBACK_ASSISTANT_ID=your_id
```

4. Deploy:
```bash
fly deploy
```

## Configure VAPI Webhook

Once deployed, add your webhook URL to VAPI:

1. Go to VAPI Dashboard → Your Assistant → Edit
2. Scroll to "Server URL" or "Webhook URL"
3. Add: `https://your-deployed-url.com/webhook/vapi`
4. Save

## How It Works

```
┌─────────────┐
│  Customer   │
│  Calls In   │
└──────┬──────┘
       │
       ▼
┌─────────────┐
│    VAPI     │
│   (rings)   │
└──────┬──────┘
       │
       ▼ No Answer
┌─────────────┐
│    VAPI     │
│   Webhook   │──────► https://your-server.com/webhook/vapi
└─────────────┘
       │
       ▼
┌─────────────────────┐
│  Your Callback      │
│  Server             │
│  1. Checks status   │
│  2. Gets phone #    │
│  3. Calls VAPI API  │
└─────┬───────────────┘
      │
      ▼
┌─────────────┐
│    VAPI     │
│  Calls Back │──────► Customer
└─────────────┘
```

## Endpoints

- `GET /` - Health check
- `GET /health` - Detailed health and configuration status
- `POST /webhook/vapi` - Main webhook endpoint (configure this in VAPI)
- `POST /webhook/vapi/test` - Test endpoint to debug webhook payloads

## Testing

### 1. Test Locally with ngrok

```bash
# Install ngrok
brew install ngrok  # or download from ngrok.com

# Start your server
python vapi_callback_server.py

# In another terminal, expose it
ngrok http 8000

# Use the ngrok URL in VAPI webhook settings temporarily
```

### 2. Make a Test Call

1. Call your VAPI number
2. Don't answer (let it ring)
3. Check server logs - you should see:
   - Webhook received
   - Call status detected as missed
   - Callback triggered
4. You should receive a callback within seconds

## Customization

### Adjust Callback Attempts Limit

Edit `vapi_callback_server.py`:

```python
MAX_CALLBACK_ATTEMPTS = 3  # Change to your desired limit
```

### Add Time-Based Restrictions

Add business hours check in `should_trigger_callback()`:

```python
from datetime import datetime

def should_trigger_callback(call_data: Dict[str, Any]) -> bool:
    # Existing checks...
    
    # Only callback during business hours (9 AM - 5 PM EST)
    now = datetime.now()
    if now.hour < 9 or now.hour >= 17:
        logger.info("Outside business hours, skipping callback")
        return False
    
    return is_missed
```

### Add Delay Before Callback

Add a delay in `trigger_vapi_callback()`:

```python
import time

def trigger_vapi_callback(phone_number: str) -> bool:
    # Wait 2 minutes before calling back
    logger.info("Waiting 2 minutes before callback...")
    time.sleep(120)
    
    # Rest of the function...
```

## Monitoring & Logs

Check logs on your deployment platform:

**Railway:**
```bash
railway logs
```

**Render:**
View logs in the Render dashboard

**Fly.io:**
```bash
fly logs
```

## Troubleshooting

### Callbacks Not Triggering

1. Check webhook is configured in VAPI
2. Check server logs for errors
3. Verify environment variables are set
4. Test with `/webhook/vapi/test` endpoint
5. Check VAPI API key permissions

### Phone Number Not Found

The webhook data structure might be different. Use the test endpoint:

```bash
curl -X POST https://your-server.com/webhook/vapi/test
```

Then check server logs to see the actual structure.

### Rate Limiting

If you hit VAPI rate limits, add exponential backoff:

```python
import time

def trigger_vapi_callback(phone_number: str, retry_count: int = 0) -> bool:
    try:
        response = requests.post(...)
        if response.status_code == 429:  # Rate limited
            if retry_count < 3:
                wait_time = 2 ** retry_count  # 1s, 2s, 4s
                time.sleep(wait_time)
                return trigger_vapi_callback(phone_number, retry_count + 1)
        # Rest of logic...
```

## Production Considerations

For production use, consider:

1. **Database for tracking attempts** - Replace in-memory dict with Redis or PostgreSQL
2. **Queue system** - Use Celery or RQ for async callback processing
3. **Error alerting** - Add Sentry or similar for error tracking
4. **Metrics** - Track callback success rates
5. **Authentication** - Add webhook signature verification if VAPI supports it

## Support

If you run into issues:
1. Check the logs first
2. Use the `/webhook/vapi/test` endpoint to debug
3. Verify all environment variables are set correctly
4. Check VAPI documentation for webhook payload changes

## License

MIT
