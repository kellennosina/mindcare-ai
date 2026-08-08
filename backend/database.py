"""
Database models and operations for the emotion-aware chatbot.

Stores user profiles, conversation history, and emotional assessment data.
"""

from sqlalchemy import create_engine, Column, String, Integer, Float, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# Database configuration
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./emotion_chatbot.db"  # Default to SQLite
)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    """User profile model."""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    full_name = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)


class ConversationHistory(Base):
    """Conversation history model."""
    __tablename__ = "conversation_history"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    user_message = Column(Text)
    assistant_response = Column(Text)
    emotion_detected = Column(String)
    distress_score = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    session_id = Column(String, index=True)


class EmotionalAssessment(Base):
    """Emotional assessment tracking."""
    __tablename__ = "emotional_assessment"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    overall_distress = Column(Float)
    anxiety_level = Column(Float)
    depression_level = Column(Float)
    coping_strength = Column(Float)
    assessment_notes = Column(Text)


class Session(Base):
    """Chat session model."""
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    session_id = Column(String, unique=True, index=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    total_messages = Column(Integer, default=0)
    max_distress_score = Column(Float, default=0)
    average_distress_score = Column(Float, default=0)


class Resource(Base):
    """Mental health resources."""
    __tablename__ = "resources"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String, index=True)
    title = Column(String)
    description = Column(Text)
    url = Column(String)
    phone = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)


# Create tables
Base.metadata.create_all(bind=engine)


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# CRUD operations

class UserDB:
    """User database operations."""
    
    @staticmethod
    def create_user(db, username: str, email: str, hashed_password: str, full_name: str = "") -> User:
        db_user = User(
            username=username,
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user
    
    @staticmethod
    def get_user_by_id(db, user_id: int) -> User:
        return db.query(User).filter(User.id == user_id).first()
    
    @staticmethod
    def get_user_by_username(db, username: str) -> User:
        return db.query(User).filter(User.username == username).first()

    @staticmethod
    def get_user_by_email(db, email: str) -> User:
        return db.query(User).filter(User.email == email).first()


class ConversationDB:
    """Conversation database operations."""
    
    @staticmethod
    def save_message(
        db,
        user_id: int,
        user_message: str,
        assistant_response: str,
        emotion_detected: str,
        distress_score: float,
        session_id: str,
    ) -> ConversationHistory:
        db_message = ConversationHistory(
            user_id=user_id,
            user_message=user_message,
            assistant_response=assistant_response,
            emotion_detected=emotion_detected,
            distress_score=distress_score,
            session_id=session_id,
        )
        db.add(db_message)
        db.commit()
        db.refresh(db_message)
        return db_message
    
    @staticmethod
    def get_user_history(db, user_id: int, limit: int = 50) -> list:
        return (
            db.query(ConversationHistory)
            .filter(ConversationHistory.user_id == user_id)
            .order_by(ConversationHistory.timestamp.desc())
            .limit(limit)
            .all()
        )
    
    @staticmethod
    def get_session_history(db, session_id: str) -> list:
        return (
            db.query(ConversationHistory)
            .filter(ConversationHistory.session_id == session_id)
            .order_by(ConversationHistory.timestamp.asc())
            .all()
        )


class SessionDB:
    """Session database operations."""
    
    @staticmethod
    def create_session(db, user_id: int, session_id: str) -> Session:
        db_session = Session(
            user_id=user_id,
            session_id=session_id,
        )
        db.add(db_session)
        db.commit()
        db.refresh(db_session)
        return db_session
    
    @staticmethod
    def end_session(db, session_id: str):
        db_session = db.query(Session).filter(Session.session_id == session_id).first()
        if db_session:
            db_session.ended_at = datetime.utcnow()
            db.commit()
    
    @staticmethod
    def update_session_stats(
        db,
        session_id: str,
        total_messages: int,
        max_distress: float,
        avg_distress: float,
    ):
        db_session = db.query(Session).filter(Session.session_id == session_id).first()
        if db_session:
            db_session.total_messages = total_messages
            db_session.max_distress_score = max_distress
            db_session.average_distress_score = avg_distress
            db.commit()
    
    @staticmethod
    def get_user_sessions(db, user_id: int, limit: int = 20):
        """Get all sessions for a user."""
        return (
            db.query(Session)
            .filter(Session.user_id == user_id)
            .order_by(Session.started_at.desc())
            .limit(limit)
            .all()
        )


class AssessmentDB:
    """Emotional assessment database operations."""
    
    @staticmethod
    def save_assessment(
        db,
        user_id: int,
        overall_distress: float,
        anxiety_level: float,
        depression_level: float,
        coping_strength: float,
        notes: str = "",
    ) -> EmotionalAssessment:
        db_assessment = EmotionalAssessment(
            user_id=user_id,
            overall_distress=overall_distress,
            anxiety_level=anxiety_level,
            depression_level=depression_level,
            coping_strength=coping_strength,
            assessment_notes=notes,
        )
        db.add(db_assessment)
        db.commit()
        db.refresh(db_assessment)
        return db_assessment
    
    @staticmethod
    def get_user_assessments(db, user_id: int, limit: int = 10) -> list:
        return (
            db.query(EmotionalAssessment)
            .filter(EmotionalAssessment.user_id == user_id)
            .order_by(EmotionalAssessment.timestamp.desc())
            .limit(limit)
            .all()
        )


class ResourceDB:
    """Resource database operations."""
    
    @staticmethod
    def add_resource(
        db,
        category: str,
        title: str,
        description: str,
        url: str,
        phone: str = None,
    ) -> Resource:
        db_resource = Resource(
            category=category,
            title=title,
            description=description,
            url=url,
            phone=phone,
        )
        db.add(db_resource)
        db.commit()
        db.refresh(db_resource)
        return db_resource
    
    @staticmethod
    def get_resources_by_category(db, category: str) -> list:
        return (
            db.query(Resource)
            .filter(
                Resource.category == category,
                Resource.is_active == True,
            )
            .all()
        )


if __name__ == "__main__":
    # Initialize database with sample resources
    db = SessionLocal()
    
    resources = [
        {
            "category": "Crisis Support",
            "title": "National Suicide Prevention Lifeline",
            "description": "24/7 support for people in crisis",
            "url": "https://suicidepreventionlifeline.org",
            "phone": "1-800-273-8255",
        },
        {
            "category": "Crisis Support",
            "title": "Crisis Text Line",
            "description": "Text HOME to 741741",
            "url": "https://www.crisistextline.org",
            "phone": "741741",
        },
        {
            "category": "Mental Health",
            "title": "NAMI - National Alliance on Mental Illness",
            "description": "Support and resources for mental illness",
            "url": "https://www.nami.org",
        },
        {
            "category": "Therapy",
            "title": "Psychology Today Therapist Finder",
            "description": "Find licensed therapists in your area",
            "url": "https://www.psychologytoday.com",
        },
    ]
    
    for resource in resources:
        existing = (
            db.query(Resource)
            .filter(Resource.title == resource["title"])
            .first()
        )
        if not existing:
            ResourceDB.add_resource(db, **resource)
    
    print("Database initialized successfully!")
