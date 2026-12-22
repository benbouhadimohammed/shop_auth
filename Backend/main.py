from fastapi import FastAPI

app = FastAPI(title="ShopDZ API")

@app.get("/")
def home():
    return {
        "message": "ShopDZ API is running"
    }