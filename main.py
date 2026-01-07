import validators
from fastapi import FastAPI, HTTPException, Depends, Request
from sqlalchemy.orm import Session
from fastapi.responses import RedirectResponse
from starlette.datastructures import URL

from shortener_app import models
from shortener_app.config import get_settings
from shortener_app.crud import create_db_url, get_db_url_by_key, get_db_url_by_secret_key, update_url_clicks, \
    deactivate_db_url_by_secret_key
from shortener_app.database import SessionLocal, engine
from shortener_app.schemas import UrlBase, UrlInfo

app = FastAPI()
models.Base.metadata.create_all(bind=engine)

@app.get("/")
def read_root():
    return "Welcome to the Shortener API :"

def raise_bad_request(message: str):
    raise HTTPException(status_code=400, detail=message)

def raise_not_found(request: str):
    message = f"URL '{request.url}' doesn't exist"
    raise HTTPException(status_code=404, detail=message)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/url", response_model=UrlInfo)
def create_url(url: UrlBase, db: Session = Depends(get_db)):
    if not validators.url(url.target_url):
        raise_bad_request(message="Your provided URL is not valid")
    db_url = create_db_url(db, url.target_url)
    return get_admin_info(db_url)

@app.get("/{url_key}")
def forward_to_target_url(url_key: str, request: Request, db: Session = Depends(get_db)):
    if db_url := get_db_url_by_key(db, url_key):
        update_url_clicks(db=db, db_url=db_url)
        return RedirectResponse(db_url.target_url)
    else:
        raise_not_found(request=request)

@app.get("/admin/{secret_key}", name="administration info", response_model=UrlInfo)
def get_url_info(secret_key: str, request: Request, db: Session = Depends(get_db)):
    if db_url := get_db_url_by_secret_key(db, secret_key):
        return get_admin_info(db_url)
    else:
        raise_not_found(request=request)

def get_admin_info(db_url: models.URL) -> UrlInfo:
    base_url = URL(get_settings().base_url)
    admin_endpoint = app.url_path_for(
        "administration info", secret_key=db_url.secret_key
    )
    db_url.url = str(base_url.replace(path=db_url.key))
    db_url.admin_url = str(base_url.replace(path=admin_endpoint))
    return db_url

@app.delete("/admin/{secret_key}")
def delete_url(
    secret_key: str, request: Request, db: Session = Depends(get_db)
):
    if db_url := deactivate_db_url_by_secret_key(db, secret_key=secret_key):
        message = f"Successfully deleted shortened URL for '{db_url.target_url}'"
        return {"detail": message}
    else:
        raise_not_found(request)
