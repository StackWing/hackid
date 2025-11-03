# Minimal FastAPI webhook receiver that forwards updates into your bot logic.
import os
from fastapi import FastAPI, Request
from telegram import Bot, Update
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.environ.get('TELEGRAM_TOKEN')
bot = Bot(TOKEN)
app = FastAPI()

@app.post('/webhook')
async def webhook_endpoint(req: Request):
    data = await req.json()
    update = Update.de_json(data, bot)
    # For production, hand this update to your dispatcher or process it.
    # This example simply responds "ok"; see README for full dispatcher wiring.
    return {'ok': True}
