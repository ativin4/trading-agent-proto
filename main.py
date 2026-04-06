import uvicorn
import logging

from app.main import app

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    print("Starting Multi-Agent Trading System...")
    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=8080, log_level="info")
    except Exception as e:
        print(f"Failed to start server: {e}")
        raise SystemExit(1)
