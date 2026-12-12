from fastapi import FastAPI


app = FastAPI(title="Event Ticket Booking System")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
