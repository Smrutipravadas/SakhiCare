from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import jwt, JWTError
from pydantic import BaseModel
from datetime import datetime, timedelta, date
from typing import Optional
import httpx
import os
from dotenv import load_dotenv


import models
from database import engine, SessionLocal
from pathlib import Path
load_dotenv(dotenv_path=Path(__file__).parent / ".env")





OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
if not OPENROUTER_API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY missing")



async def call_openrouter(prompt: str) -> str:
    async with httpx.AsyncClient(timeout=60) as client:
        res = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost",
                "X-Title": "SakhiCare",
            },
            json={
                "model": "mistralai/mistral-7b-instruct",
                "messages": [
                    {"role": "system", "content": "You are Sakhi, a caring women’s health companion."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7,
                "max_tokens": 200
            }
        )

    print("🔴 OpenRouter status:", res.status_code)
    print("🔴 OpenRouter raw response:", res.text)

    if res.status_code != 200:
        raise RuntimeError("OpenRouter request failed")

    data = res.json()

    if "choices" not in data:
        raise RuntimeError(f"Unexpected response: {data}")

    return data["choices"][0]["message"]["content"].strip()








# -------------------------------------------------
# APP
# -------------------------------------------------
app = FastAPI(title="SakhiCare Backend")
models.Base.metadata.create_all(bind=engine)

# -------------------------------------------------
# DATABASE
# -------------------------------------------------
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# -------------------------------------------------
# AUTH
# -------------------------------------------------
security = HTTPBearer()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

SECRET_KEY = "SECRET123"
ALGORITHM = "HS256"

def hash_password(p): 
    return pwd_context.hash(p)

def verify_password(p, h): 
    return pwd_context.verify(p, h)

def create_access_token(data: dict):
    data["exp"] = datetime.utcnow() + timedelta(hours=1)
    return jwt.encode(data, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(
    cred: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(cred.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user = db.query(models.User).get(payload["user_id"])
        if not user:
            raise HTTPException(401)
        return user
    except JWTError:
        raise HTTPException(401)

# -------------------------------------------------
# SCHEMAS
# -------------------------------------------------
class Signup(BaseModel):
    name: str
    email: str
    password: str

class Login(BaseModel):
    email: str
    password: str

class HealthLogReq(BaseModel):
    mood: int                 # 1–5
    physical_work_hours: float
    sleep_hours: float
    height_cm: float
    weight_kg: float
    blood_group: str
    
class PeriodReq(BaseModel):
    last_period_start: date
    cycle_length: int
    period_length: int
    
class AskReq(BaseModel):
    message: str
    
class CareCircleReq(BaseModel):
    name: str
    relation: str
    phone: str
    

   

# -------------------------------------------------
# AUTH ROUTES
# -------------------------------------------------
@app.post("/signup")
def signup(data: Signup, db: Session = Depends(get_db)):
    if db.query(models.User).filter_by(email=data.email).first():
        raise HTTPException(400, "Email exists")

    user = models.User(
        name=data.name,
        email=data.email,
        password=hash_password(data.password)
    )
    db.add(user)
    db.commit()
    return {"message": "Registered"}

@app.post("/login")
def login(data: Login, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(email=data.email).first()
    if not user or not verify_password(data.password, user.password):
        raise HTTPException(401)
    return {"token": create_access_token({"user_id": user.id})}

# -------------------------------------------------
# HEALTH LOG
# -------------------------------------------------
@app.post("/health-log")
def health_log(data: HealthLogReq, user=Depends(get_current_user), db=Depends(get_db)):
    log = models.HealthLog(
        user_id=user.id,
        mood=data.mood,
        physical_work_hours=data.physical_work_hours,
        sleep_hours=data.sleep_hours,
        height_cm=data.height_cm,
        weight_kg=data.weight_kg,
        blood_group=data.blood_group
    )
    db.add(log)
    db.commit()
    return {"message": "Health log saved"}

# -------------------------------------------------
# BURNOUT + INSIGHTS (ALL FACTORS)
# -------------------------------------------------
@app.get("/insights")
def insights(user=Depends(get_current_user), db: Session = Depends(get_db)):
    logs = db.query(models.HealthLog).filter_by(user_id=user.id).all()
    if not logs:
        return {
            "burnout_level": "No data",
            "burnout_score": 0,
            "alert_care_circle": False
        }

    avg_mood = sum(l.mood for l in logs) / len(logs)
    avg_sleep = sum(l.sleep_hours for l in logs) / len(logs)
    avg_work = sum(l.physical_work_hours for l in logs) / len(logs)

    latest = logs[-1]
    height_m = latest.height_cm / 100
    bmi = round(latest.weight_kg / (height_m ** 2), 1)

    score = 0

    # Mood
    if avg_mood <= 2:
        score += 2

    # Sleep
    if avg_sleep < 6:
        score += 2

    # Work
    if avg_work >= 8:
        score += 2

    # BMI
    if bmi < 18.5 or bmi > 25:
        score += 2

    # Combined stress
    if avg_sleep < 6 and avg_work >= 8:
        score += 2

    if score >= 7:
        level = "High"
        alert = True
        suggestion = "High burnout detected. Please rest and contact your care circle."
    elif score >= 4:
        level = "Medium"
        alert = False
        suggestion = "Moderate stress detected. Improve sleep and nutrition."
    else:
        level = "Low"
        alert = False
        suggestion = "You are doing well. Maintain your routine."

    return {
        "avg_mood": round(avg_mood, 1),
        "avg_sleep": round(avg_sleep, 1),
        "avg_work": round(avg_work, 1),
        "bmi": bmi,
        "burnout_score": score,
        "burnout_level": level,
        "burnout_suggestion": suggestion,
        "alert_care_circle": alert
    }

# -------------------------------------------------
# PERIOD
# -------------------------------------------------
@app.post("/period")
def save_period(data: PeriodReq, user=Depends(get_current_user), db=Depends(get_db)):
    period = db.query(models.PeriodCycle).filter_by(user_id=user.id).first()
    if period:
        period.last_period_start = data.last_period_start
        period.cycle_length = data.cycle_length
        period.period_length = data.period_length
    else:
        period = models.PeriodCycle(user_id=user.id, **data.dict())
        db.add(period)

    db.commit()
    return {"message": "Period saved"}



@app.get("/period")
def get_period(user=Depends(get_current_user), db=Depends(get_db)):
    period = db.query(models.PeriodCycle).filter_by(user_id=user.id).first()
    if not period:
        return {"message": "No period data"}

    last_period_date = (
        period.last_period_start.date()
        if isinstance(period.last_period_start, datetime)
        else period.last_period_start
    )

    days = (date.today() - last_period_date).days

    if days < period.period_length:
        phase = "menstrual"
    elif days < 14:
        phase = "follicular"
    elif days < period.cycle_length - 5:
        phase = "ovulation"
    else:
        phase = "luteal"

    next_period = last_period_date + timedelta(days=period.cycle_length)

    return {
        "current_phase": phase,
        "expected_next_period": next_period.isoformat(),
        "days_remaining": max((next_period - date.today()).days, 0)
    }






# ---------------- ASK SAKHI ----------------
@app.post("/ask-sakhi")
async def ask_sakhi(
    data: AskReq,
    user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    period = db.query(models.PeriodCycle)\
        .filter(models.PeriodCycle.user_id == user.id)\
        .first()

    phase = "unknown"

    if period:
        last_period_date = (
            period.last_period_start.date()
            if isinstance(period.last_period_start, datetime)
            else period.last_period_start
        )
        days = (date.today() - last_period_date).days

        if days < period.period_length:
            phase = "menstrual"
        elif days < 14:
            phase = "follicular"
        elif days < period.cycle_length - 5:
            phase = "ovulation"
        else:
            phase = "luteal"

    prompt = f"""
You are Sakhi, a caring and empathetic women’s health companion.

Context:
- Current menstrual phase: {phase}

Rules:
- No diagnosis
- No medicines
- Emotional support only

User message:
"{data.message}"

Reply gently and supportively.
"""

    try:
        reply = await call_openrouter(prompt)
    except Exception as e:
        print("❌ OpenRouter error:", e)
        reply = "I’m here with you 💗. Please take a deep breath and rest."

    return {"reply": reply}



#----------------------carecircle--------------
#--------------------------------------------

@app.post("/care-circle")
def add_care_circle(
    data: CareCircleReq,
    user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    care = models.CareCircle(
        user_id=user.id,
        name=data.name,
        relation=data.relation,
        phone=data.phone
    )
    db.add(care)
    db.commit()
    db.refresh(care)

    return {"message": "Care circle saved"}




