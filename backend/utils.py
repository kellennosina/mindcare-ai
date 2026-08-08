"""
Utils and helper functions for the application
"""

import json
import os
from pathlib import Path
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manage application configuration."""
    
    def __init__(self, config_file='.env'):
        self.config = self._load_config(config_file)
    
    def _load_config(self, config_file):
        """Load configuration from file."""
        config = {}
        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        key, value = line.split('=', 1)
                        config[key.strip()] = value.strip()
        return config
    
    def get(self, key, default=None):
        """Get configuration value."""
        return self.config.get(key, default)


class DataLogger:
    """Log conversations and metrics."""
    
    def __init__(self, log_dir='logs'):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
    
    def log_conversation(self, user_id, session_id, message_data):
        """Log conversation data."""
        log_file = self.log_dir / f"conversation_{user_id}.jsonl"
        with open(log_file, 'a') as f:
            data = {
                'timestamp': datetime.utcnow().isoformat(),
                'session_id': session_id,
                'user_message': message_data.get('user_message'),
                'assistant_response': message_data.get('assistant_response'),
                'emotion': message_data.get('emotion'),
                'distress_score': message_data.get('distress_score'),
            }
            f.write(json.dumps(data) + '\n')
    
    def log_metrics(self, metrics):
        """Log application metrics."""
        log_file = self.log_dir / 'metrics.jsonl'
        with open(log_file, 'a') as f:
            data = {
                'timestamp': datetime.utcnow().isoformat(),
                **metrics
            }
            f.write(json.dumps(data) + '\n')


class ResponseBuilder:
    """Build standardized API responses."""
    
    @staticmethod
    def success(data, message="Success"):
        """Build success response."""
        return {
            "status": "success",
            "message": message,
            "data": data,
        }
    
    @staticmethod
    def error(error, message="Error"):
        """Build error response."""
        return {
            "status": "error",
            "message": message,
            "error": str(error),
        }
    
    @staticmethod
    def paginated(items, total, page, page_size):
        """Build paginated response."""
        return {
            "status": "success",
            "data": items,
            "pagination": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "pages": (total + page_size - 1) // page_size,
            }
        }


class EmotionMapper:
    """Map emotions to categories."""
    
    POSITIVE_EMOTIONS = {
        'joy', 'admiration', 'approval', 'caring', 'excitement',
        'gratitude', 'love', 'optimism', 'pride', 'relief'
    }
    
    NEGATIVE_EMOTIONS = {
        'anger', 'annoyance', 'disappointment', 'disapproval',
        'disgust', 'embarrassment', 'fear', 'grief', 'nervousness',
        'remorse', 'sadness'
    }
    
    NEUTRAL_EMOTIONS = {
        'curiosity', 'confusion', 'desire', 'realization', 'surprise', 'neutral'
    }
    
    @classmethod
    def categorize(cls, emotion):
        """Categorize emotion."""
        emotion = emotion.lower()
        if emotion in cls.POSITIVE_EMOTIONS:
            return 'positive'
        elif emotion in cls.NEGATIVE_EMOTIONS:
            return 'negative'
        elif emotion in cls.NEUTRAL_EMOTIONS:
            return 'neutral'
        else:
            return 'unknown'
    
    @classmethod
    def get_support_message(cls, emotion_category):
        """Get support message for emotion category."""
        messages = {
            'positive': 'I'm glad you're feeling good! Let's continue with positive energy.',
            'negative': 'I can sense you might be going through a tough time. I'm here to listen and support you.',
            'neutral': 'Tell me more about what's on your mind.',
            'unknown': 'Thank you for sharing. How are you feeling?'
        }
        return messages.get(emotion_category, "I'm here to help.")


class RiskAssessment:
    """Assess risk level based on distress scores and content."""
    
    @staticmethod
    def assess_risk(distress_score, content=None):
        """Assess risk level."""
        risk_level = 'low'
        
        if distress_score > 0.8:
            risk_level = 'high'
        elif distress_score > 0.5:
            risk_level = 'moderate'
        
        # Check for crisis keywords
        crisis_keywords = [
            'suicide', 'kill myself', 'hurt myself', 'self harm',
            'overdose', 'harm', 'die', 'death wish'
        ]
        
        if content:
            content_lower = content.lower()
            if any(keyword in content_lower for keyword in crisis_keywords):
                risk_level = 'crisis'
        
        return risk_level
    
    @staticmethod
    def get_resource_recommendation(risk_level):
        """Get resource based on risk level."""
        recommendations = {
            'low': 'Resource: Online mental health guides and self-care tips',
            'moderate': 'Resource: Connect with a mental health counselor',
            'high': 'Resource: Contact your healthcare provider or mental health professional',
            'crisis': 'URGENT: Call National Suicide Prevention Lifeline: 1-800-273-8255 or text HOME to 741741'
        }
        return recommendations.get(risk_level, '')


def ensure_logs_directory():
    """Ensure logs directory exists."""
    logs_dir = Path('logs')
    logs_dir.mkdir(exist_ok=True)
    return logs_dir


if __name__ == "__main__":
    # Test utils
    ensure_logs_directory()
    
    config = ConfigManager()
    logger.info("Configuration loaded")
    
    logger.info(f"Database URL: {config.get('DATABASE_URL', 'Not set')}")
    
    # Test response builder
    response = ResponseBuilder.success(
        {'message': 'Hello'}, 
        'API test successful'
    )
    print(json.dumps(response, indent=2))
    
    # Test emotion mapper
    emotion = 'sadness'
    category = EmotionMapper.categorize(emotion)
    print(f"\nEmotion '{emotion}' -> Category: {category}")
    print(f"Support message: {EmotionMapper.get_support_message(category)}")
    
    # Test risk assessment
    distress = 0.85
    risk = RiskAssessment.assess_risk(distress)
    print(f"\nDistress score: {distress} -> Risk level: {risk}")
    print(f"Recommendation: {RiskAssessment.get_resource_recommendation(risk)}")
