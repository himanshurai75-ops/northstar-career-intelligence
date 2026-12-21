from backend.northstar.local_runtime import configure
configure()
import psycopg
from fastapi import FastAPI, Response
from backend.northstar.db import check_database

from contextlib import asynccontextmanager
from threading import Event, Thread


@asynccontextmanager
async def lifespan(app):
    from backend.northstar.apify_search import monitor
    stop=Event()
    thread=Thread(target=monitor,args=(stop,),daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()


app = FastAPI(lifespan=lifespan,title="Northstar Career Intelligence", version="1.0")


@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0", "application_folders": True, "shared_resume_folder": True, "apify_search": True}


@app.get("/ready")
def ready(response: Response):
    response.headers["Cache-Control"] = "no-store"
    if check_database(psycopg.connect, psycopg.Error):
        return {"status": "ready"}
    response.status_code = 503
    return {"status": "unavailable"}

from backend.northstar.api.private import install
install(app)
