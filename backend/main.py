"""
Main FastAPI application for Emotion-Aware Psychological First Aid Chatbot.

Integrates BERT-based emotional distress detection with PFA-GPT chatbot.
"""

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, List
import uuid
import json
from datetime import datetime, timedelta
import logging

from emotion_classifier import EmotionClassifier
from pfa_chatbot import PFAChatbot
from gemini_chatbot import GeminiChatbot
from database import (
    get_db,
    SessionLocal,
    UserDB,
    ConversationDB,
    SessionDB,
    AssessmentDB,
    ResourceDB,
    Base,
    engine,
)
import auth
import schemas

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Emotion-Aware Psychological First Aid Chatbot",
    description="BERT-based emotional distress detection with PFA-GPT support",
    version="1.0.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create database tables on startup
@app.on_event("startup")
async def startup_event():
    logger.info("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("✓ Database tables created")

# Load models
logger.info("Loading models...")

# Initialize Gemini chatbot first (always use it)
try:
    gemini_chatbot = GeminiChatbot()
    logger.info("✓ Gemini chatbot initialized")
    pfa_chatbot = gemini_chatbot  # Use Gemini as primary chatbot
except Exception as e:
    logger.error(f"Gemini chatbot initialization failed: {e}")
    pfa_chatbot = None

# Load emotion classifier (optional)
try:
    emotion_classifier = EmotionClassifier("models/classifier")
    logger.info("✓ Emotion classifier loaded")
except Exception as e:
    logger.warning(f"Emotion classifier not found: {e}. Will use basic emotion detection.")
    emotion_classifier = None

# Global session management
active_sessions = {}


# ==================== Pydantic Models ====================

class MessageRequest(BaseModel):
    message: str
    user_id: Optional[int] = None


class EmotionAnalysisResponse(BaseModel):
    text: str
    is_distressed: bool
    distress_score: float
    label: str
    confidence: float


class ChatbotResponse(BaseModel):
    response: str
    user_input: str
    distress_detected: bool
    distress_score: float
    emotion_label: str
    session_id: str
    timestamp: str


class AssessmentCreate(BaseModel):
    overall_distress: float
    anxiety_level: float
    depression_level: float
    coping_strength: float
    notes: Optional[str] = ""


class ResourceResponse(BaseModel):
    id: int
    category: str
    title: str
    description: str
    url: str
    phone: Optional[str] = None


# ==================== Health Check ====================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "models": {
            "emotion_classifier": emotion_classifier is not None,
            "pfa_chatbot": pfa_chatbot is not None,
            "chatbot_type": "gemini" if pfa_chatbot else "none"
        },
        "message": "Gemini AI chatbot is ready!" if pfa_chatbot else "Chatbot not available"
    }


# ==================== User Authentication ====================

@app.post("/api/users/signup", response_model=schemas.Token)
async def signup(user: schemas.UserCreate, db=Depends(get_db)):
    try:
        db_user = UserDB.get_user_by_email(db, email=user.email)
        if db_user:
            raise HTTPException(status_code=400, detail="Email already registered")
        hashed_password = auth.get_password_hash(user.password)
        db_user = UserDB.create_user(db=db, username=user.username, email=user.email, hashed_password=hashed_password, full_name=user.full_name)
        access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = auth.create_access_token(
            data={"sub": user.email}, expires_delta=access_token_expires
        )
        return {"access_token": access_token, "token_type": "bearer"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Signup error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/token", response_model=schemas.Token)
async def login_for_access_token(form_data: schemas.UserLogin, db=Depends(get_db)):
    user = UserDB.get_user_by_email(db, email=form_data.email)
    if not user or not auth.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(minutes=auth.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth.create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/api/users/me")
async def read_users_me(current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    return current_user


# ==================== Emotion Analysis ====================

@app.post("/api/analyze-emotion", response_model=EmotionAnalysisResponse)
async def analyze_emotion(request: MessageRequest, current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Analyze emotional content of text."""
    if not emotion_classifier:
        raise HTTPException(
            status_code=503,
            detail="Emotion classifier not available. Please train the model first.",
        )
    
    result = emotion_classifier.predict(request.message)
    return EmotionAnalysisResponse(**result)


@app.post("/api/analyze-emotions-batch")
async def analyze_emotions_batch(messages: List[str], current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Analyze emotions for multiple messages."""
    if not emotion_classifier:
        raise HTTPException(
            status_code=503,
            detail="Emotion classifier not available. Please train the model first.",
        )
    
    results = emotion_classifier.predict_batch(messages)
    return {"results": results, "count": len(results)}


# ==================== Helper Functions ====================

def detect_basic_emotion(text: str) -> dict:
    """Basic emotion detection using keyword matching when classifier is not available."""
    text_lower = text.lower()
    
    # Emotion keywords
    sadness_words = ['sad', 'depressed', 'unhappy', 'down', 'miserable', 'heartbroken', 'lonely', 'empty']
    anger_words = ['angry', 'mad', 'furious', 'annoyed', 'irritated', 'frustrated', 'rage']
    fear_words = ['scared', 'afraid', 'anxious', 'worried', 'nervous', 'terrified', 'panic', 'fear']
    joy_words = ['happy', 'joy', 'excited', 'great', 'wonderful', 'amazing', 'glad', 'grateful']
    distress_words = ['help', 'crisis', 'emergency', 'suicide', 'hurt', 'pain', 'suffer', 'die', 'kill']
    
    # Check for emotions
    emotion_scores = {
        'sadness': sum(1 for word in sadness_words if word in text_lower),
        'anger': sum(1 for word in anger_words if word in text_lower),
        'fear': sum(1 for word in fear_words if word in text_lower),
        'joy': sum(1 for word in joy_words if word in text_lower),
    }
    
    # Check for distress
    distress_count = sum(1 for word in distress_words if word in text_lower)
    is_distressed = distress_count > 0 or any(score > 1 for score in emotion_scores.values())
    
    # Get dominant emotion
    if max(emotion_scores.values()) > 0:
        label = max(emotion_scores, key=emotion_scores.get)
    else:
        label = 'neutral'
    
    # Calculate distress score (0.0 to 1.0)
    max_emotion_score = max(emotion_scores.values())
    distress_score = min((distress_count * 0.3 + max_emotion_score * 0.2), 1.0)
    
    return {
        "is_distressed": is_distressed,
        "distress_score": distress_score,
        "label": label,
        "confidence": 0.6  # Lower confidence for keyword-based detection
    }


# ==================== Chatbot ====================

@app.post("/api/chat", response_model=ChatbotResponse)
async def chat(request: MessageRequest, db=Depends(get_db), current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Send message to chatbot and get PFA-guided response."""
    if not pfa_chatbot:
        raise HTTPException(
            status_code=503,
            detail="Chatbot not available. Please check GEMINI_API_KEY in .env file.",
        )
    
    # Analyze emotion (use basic detection if classifier not available)
    if emotion_classifier:
        emotion_result = emotion_classifier.predict(request.message)
    else:
        # Basic emotion detection based on keywords
        emotion_result = detect_basic_emotion(request.message)
    
    # Generate response with emotion context
    response_result = pfa_chatbot.generate_response(request.message, emotion_context=emotion_result)
    
    user_id = current_user.id
    session_id = None
    
    # Create session if not exists and save conversation
    try:
        if user_id:
            session_id = active_sessions.get(user_id)
            if not session_id:
                session_id = str(uuid.uuid4())
                active_sessions[user_id] = session_id
                logger.info(f"Creating new session {session_id} for user {user_id}")
                SessionDB.create_session(db, user_id, session_id)
            
            # Save conversation
            logger.info(f"Saving message to session {session_id}")
            ConversationDB.save_message(
                db,
                user_id=user_id,
                user_message=request.message,
                assistant_response=response_result["response"],
                emotion_detected=emotion_result["label"],
                distress_score=emotion_result["distress_score"],
                session_id=session_id,
            )
            logger.info("Message saved successfully")
        else:
            session_id = str(uuid.uuid4())
    except Exception as e:
        logger.error(f"Error saving conversation: {str(e)}")
        # Continue even if saving fails
        if not session_id:
            session_id = str(uuid.uuid4())
    
    return ChatbotResponse(
        response=response_result["response"],
        user_input=request.message,
        distress_detected=emotion_result["is_distressed"],
        distress_score=emotion_result["distress_score"],
        emotion_label=emotion_result["label"],
        session_id=session_id,
        timestamp=datetime.utcnow().isoformat(),
    )


@app.post("/api/chat/reset")
async def reset_chat(current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Reset chatbot conversation."""
    if pfa_chatbot:
        pfa_chatbot.reset_conversation()
    
    user_id = current_user.id
    if user_id and user_id in active_sessions:
        session_id = active_sessions.pop(user_id)
        db = SessionLocal()
        SessionDB.end_session(db, session_id)
        db.close()
    
    return {"message": "Conversation reset"}


# ==================== Conversation History ====================

@app.get("/api/conversation-history")
async def get_conversation_history(limit: int = 50, db=Depends(get_db), current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Get conversation history for user."""
    user_id = current_user.id
    history = ConversationDB.get_user_history(db, user_id, limit)
    return {
        "user_id": user_id,
        "count": len(history),
        "messages": [
            {
                "id": msg.id,
                "user_message": msg.user_message,
                "assistant_response": msg.assistant_response,
                "emotion_detected": msg.emotion_detected,
                "distress_score": msg.distress_score,
                "timestamp": msg.timestamp.isoformat(),
            }
            for msg in history
        ],
    }


@app.get("/api/session-history/{session_id}")
async def get_session_history(session_id: str, db=Depends(get_db), current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Get conversation history for a session."""
    history = ConversationDB.get_session_history(db, session_id)
    return {
        "session_id": session_id,
        "count": len(history),
        "messages": [
            {
                "user_message": msg.user_message,
                "assistant_response": msg.assistant_response,
                "emotion_detected": msg.emotion_detected,
                "distress_score": msg.distress_score,
                "timestamp": msg.timestamp.isoformat(),
            }
            for msg in history
        ],
    }


@app.get("/api/sessions")
async def get_user_sessions(db=Depends(get_db), current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Get all sessions for the current user."""
    user_id = current_user.id
    sessions = SessionDB.get_user_sessions(db, user_id)
    return {
        "user_id": user_id,
        "count": len(sessions),
        "sessions": [
            {
                "session_id": session.session_id,
                "started_at": session.started_at.isoformat() if session.started_at else None,
                "ended_at": session.ended_at.isoformat() if session.ended_at else None,
                "total_messages": session.total_messages,
                "max_distress_score": session.max_distress_score,
                "average_distress_score": session.average_distress_score,
            }
            for session in sessions
        ],
    }


# ==================== Assessment ====================

@app.post("/api/assessment")
async def save_assessment(assessment: AssessmentCreate, db=Depends(get_db), current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Save emotional assessment."""
    user_id = current_user.id
    db_assessment = AssessmentDB.save_assessment(
        db,
        user_id=user_id,
        overall_distress=assessment.overall_distress,
        anxiety_level=assessment.anxiety_level,
        depression_level=assessment.depression_level,
        coping_strength=assessment.coping_strength,
        notes=assessment.notes,
    )
    
    return {
        "id": db_assessment.id,
        "user_id": db_assessment.user_id,
        "timestamp": db_assessment.timestamp.isoformat(),
        "overall_distress": db_assessment.overall_distress,
        "anxiety_level": db_assessment.anxiety_level,
        "depression_level": db_assessment.depression_level,
        "coping_strength": db_assessment.coping_strength,
    }


@app.get("/api/assessment")
async def get_assessments(limit: int = 10, db=Depends(get_db), current_user: schemas.UserCreate = Depends(auth.get_current_user)):
    """Get emotional assessments for user."""
    user_id = current_user.id
    assessments = AssessmentDB.get_user_assessments(db, user_id, limit)
    return {
        "user_id": user_id,
        "count": len(assessments),
        "assessments": [
            {
                "id": a.id,
                "timestamp": a.timestamp.isoformat(),
                "overall_distress": a.overall_distress,
                "anxiety_level": a.anxiety_level,
                "depression_level": a.depression_level,
                "coping_strength": a.coping_strength,
                "notes": a.assessment_notes,
            }
            for a in assessments
        ],
    }


# ==================== Mental Health Resources ====================

@app.get("/api/resources/{category}")
async def get_resources(category: str, db=Depends(get_db)):
    """Get mental health resources by category."""
    resources = ResourceDB.get_resources_by_category(db, category)
    return {
        "category": category,
        "count": len(resources),
        "resources": [
            {
                "id": r.id,
                "title": r.title,
                "description": r.description,
                "url": r.url,
                "phone": r.phone,
            }
            for r in resources
        ],
    }


@app.get("/api/resources")
async def get_all_resources(db=Depends(get_db)):
    """Get all available resource categories."""
    from sqlalchemy import distinct
    categories = db.query(distinct(ResourceDB.category)).all()
    return {
        "categories": [c[0] for c in categories],
    }


# ==================== Root ====================

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Emotion-Aware Psychological First Aid Chatbot",
        "version": "1.0.0",
        "description": "BERT-based emotional distress detection with PFA-GPT chatbot",
        "documentation": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        app,
        host="localhost",
        port=8000,
        log_level="info",
    )
