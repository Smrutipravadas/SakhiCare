from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime

from database import Base

# ---------------- USER ----------------
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    email = Column(String, unique=True, index=True)
    password = Column(String)

    health_logs = relationship("HealthLog", back_populates="user")
    period = relationship("PeriodCycle", back_populates="user", uselist=False)
    care_circle = relationship("CareCircle", back_populates="user")


# ---------------- HEALTH LOG ----------------
class HealthLog(Base):
    __tablename__ = "health_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))

    mood = Column(Integer)                     # 1–5
    physical_work_hours = Column(Float)
    sleep_hours = Column(Float)

    height_cm = Column(Float)                  # ✅ NEW
    weight_kg = Column(Float)                  # ✅ NEW
    blood_group = Column(String)               # ✅ NEW

    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="health_logs")


# ---------------- PERIOD CYCLE ----------------
class PeriodCycle(Base):
    __tablename__ = "period_cycles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))

    last_period_start = Column(DateTime)
    cycle_length = Column(Integer)
    period_length = Column(Integer)

    user = relationship("User", back_populates="period")


# ---------------- CARE CIRCLE ----------------
class CareCircle(Base):
    __tablename__ = "care_circles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    name = Column(String, nullable=False)
    relation = Column(String, nullable=False)
    phone = Column(String, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", backref="care_circles")
