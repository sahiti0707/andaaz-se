from fastapi import FastAPI
app = FastAPI()

@app.get("/")
def root():
    return {"message": "andaaz-se backend is running"}
