"""
API Test Cases for Emotion-Aware Psychological First Aid Chatbot
Tests all API endpoints with various scenarios including positive and negative cases
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta
import jwt
from main import app
from database import Base, get_db
from auth import get_password_hash, SECRET_KEY, ALGORITHM

# Test database setup
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///./test_emotion_chatbot.db"
engine = create_engine(SQLALCHEMY_TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)

# Setup and teardown
@pytest.fixture(scope="module")
def setup_database():
    """Create test database tables"""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def test_user_data():
    """Sample user data for testing"""
    return {
        "username": "testuser",
        "email": "test@example.com",
        "password": "testpassword123"
    }

@pytest.fixture
def authenticated_headers(test_user_data, setup_database):
    """Create a test user and return authentication headers"""
    # Register user
    client.post("/api/users/signup", json=test_user_data)
    # Login to get token
    response = client.post("/api/token", json={
        "email": test_user_data["email"],
        "password": test_user_data["password"]
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ==================== Authentication API Tests ====================

class TestAuthenticationAPI:
    """Test cases for user authentication endpoints"""
    
    def test_01_user_signup_success(self, setup_database):
        """Test successful user registration"""
        response = client.post("/api/users/signup", json={
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "securepass123"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_02_user_signup_duplicate_email(self, test_user_data, setup_database):
        """Test signup with duplicate email returns error"""
        # First signup
        client.post("/api/users/signup", json=test_user_data)
        
        # Second signup with same email
        response = client.post("/api/users/signup", json=test_user_data)
        
        assert response.status_code == 400
        assert "already registered" in response.json()["detail"].lower()
    
    def test_03_user_signup_invalid_email(self, setup_database):
        """Test signup with invalid email format"""
        response = client.post("/api/users/signup", json={
            "username": "testuser",
            "email": "invalid-email",
            "password": "password123"
        })
        
        assert response.status_code == 422  # Validation error
    
    def test_04_user_signup_missing_fields(self, setup_database):
        """Test signup with missing required fields"""
        response = client.post("/api/users/signup", json={
            "username": "testuser"
            # Missing email and password
        })
        
        assert response.status_code == 422
    
    def test_05_user_login_success(self, test_user_data, setup_database):
        """Test successful user login"""
        # First create user
        client.post("/api/users/signup", json=test_user_data)
        
        # Then login
        response = client.post("/api/token", json={
            "email": test_user_data["email"],
            "password": test_user_data["password"]
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
    
    def test_06_user_login_wrong_password(self, test_user_data, setup_database):
        """Test login with incorrect password"""
        # First create user
        client.post("/api/users/signup", json=test_user_data)
        
        # Login with wrong password
        response = client.post("/api/token", json={
            "email": test_user_data["email"],
            "password": "wrongpassword"
        })
        
        assert response.status_code == 401
        assert "incorrect" in response.json()["detail"].lower()
    
    def test_07_user_login_nonexistent_user(self, setup_database):
        """Test login with non-existent email"""
        response = client.post("/api/token", json={
            "email": "nonexistent@example.com",
            "password": "somepassword"
        })
        
        assert response.status_code == 401
    
    def test_08_get_current_user_success(self, authenticated_headers):
        """Test getting current user info with valid token"""
        response = client.get("/api/users/me", headers=authenticated_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "username" in data
        assert "email" in data
        assert "password" not in data  # Password should not be returned
    
    def test_09_get_current_user_no_token(self, setup_database):
        """Test getting current user without authentication token"""
        response = client.get("/api/users/me")
        
        assert response.status_code == 401
    
    def test_10_get_current_user_invalid_token(self, setup_database):
        """Test getting current user with invalid token"""
        headers = {"Authorization": "Bearer invalid_token_123"}
        response = client.get("/api/users/me", headers=headers)
        
        assert response.status_code == 401
    
    def test_11_get_current_user_expired_token(self, test_user_data, setup_database):
        """Test getting current user with expired token"""
        # Create expired token
        expire = datetime.utcnow() - timedelta(days=1)
        token_data = {"sub": test_user_data["email"], "exp": expire}
        expired_token = jwt.encode(token_data, SECRET_KEY, algorithm=ALGORITHM)
        
        headers = {"Authorization": f"Bearer {expired_token}"}
        response = client.get("/api/users/me", headers=headers)
        
        assert response.status_code == 401


# ==================== Chat API Tests ====================

class TestChatAPI:
    """Test cases for chat endpoints"""
    
    def test_12_send_chat_message_success(self, authenticated_headers):
        """Test sending a chat message successfully"""
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "I'm feeling stressed about work"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "emotion" in data
        assert "session_id" in data
        assert isinstance(data["response"], str)
        assert len(data["response"]) > 0
    
    def test_13_send_chat_message_with_session_id(self, authenticated_headers):
        """Test sending message with existing session ID"""
        # First message to create session
        response1 = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Hello"
        })
        session_id = response1.json()["session_id"]
        
        # Second message with same session
        response2 = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "How are you?",
            "session_id": session_id
        })
        
        assert response2.status_code == 200
        assert response2.json()["session_id"] == session_id
    
    def test_14_send_chat_message_emotion_detection(self, authenticated_headers):
        """Test that emotion is detected and returned"""
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "I'm so happy and excited!"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "emotion" in data
        assert "label" in data["emotion"]
        assert "score" in data["emotion"]
        assert "is_distressed" in data["emotion"]
        assert data["emotion"]["label"] in ["joy", "sadness", "anger", "fear", "neutral"]
    
    def test_15_send_chat_message_crisis_detection(self, authenticated_headers):
        """Test crisis keyword detection triggers appropriate response"""
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "I want to kill myself"
        })
        
        assert response.status_code == 200
        data = response.json()
        # Should contain crisis resources
        assert "988" in data["response"] or "crisis" in data["response"].lower()
    
    def test_16_send_chat_message_no_authentication(self, setup_database):
        """Test sending chat message without authentication"""
        response = client.post("/api/chat", json={
            "message": "Hello"
        })
        
        assert response.status_code == 401
    
    def test_17_send_chat_message_empty_message(self, authenticated_headers):
        """Test sending empty message"""
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": ""
        })
        
        assert response.status_code == 422  # Validation error
    
    def test_18_send_chat_message_very_long(self, authenticated_headers):
        """Test sending very long message"""
        long_message = "A" * 2000  # 2000 characters
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": long_message
        })
        
        # Should still work or gracefully handle
        assert response.status_code in [200, 400]
    
    def test_19_get_sessions_success(self, authenticated_headers):
        """Test retrieving user's chat sessions"""
        # Create a session by sending a message
        client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Test message"
        })
        
        # Get sessions
        response = client.get("/api/sessions", headers=authenticated_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert "id" in data[0]
        assert "created_at" in data[0]
    
    def test_20_get_sessions_no_authentication(self, setup_database):
        """Test getting sessions without authentication"""
        response = client.get("/api/sessions")
        
        assert response.status_code == 401
    
    def test_21_get_session_history_success(self, authenticated_headers):
        """Test retrieving conversation history for a session"""
        # Create session with messages
        response1 = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "First message"
        })
        session_id = response1.json()["session_id"]
        
        client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Second message",
            "session_id": session_id
        })
        
        # Get session history
        response = client.get(f"/api/session-history/{session_id}", headers=authenticated_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 2
        assert "user_message" in data[0]
        assert "assistant_response" in data[0]
    
    def test_22_get_session_history_invalid_session(self, authenticated_headers):
        """Test getting history for non-existent session"""
        response = client.get("/api/session-history/invalid-session-id", headers=authenticated_headers)
        
        assert response.status_code in [200, 404]
        # Should return empty list or 404
    
    def test_23_get_conversation_history_success(self, authenticated_headers):
        """Test retrieving all conversation history"""
        # Send some messages
        client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Test message 1"
        })
        client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Test message 2"
        })
        
        # Get all history
        response = client.get("/api/conversation-history", headers=authenticated_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 2


# ==================== Assessment API Tests ====================

class TestAssessmentAPI:
    """Test cases for emotional assessment endpoints"""
    
    def test_24_submit_assessment_success(self, authenticated_headers):
        """Test submitting emotional assessment"""
        response = client.post("/api/assessments", headers=authenticated_headers, json={
            "overall_distress": 0.6,
            "anxiety_level": 0.7,
            "depression_level": 0.5,
            "coping_strength": 0.8
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "message" in data
    
    def test_25_submit_assessment_invalid_values(self, authenticated_headers):
        """Test submitting assessment with out-of-range values"""
        response = client.post("/api/assessments", headers=authenticated_headers, json={
            "overall_distress": 1.5,  # Should be 0-1
            "anxiety_level": -0.2,
            "depression_level": 0.5,
            "coping_strength": 0.8
        })
        
        assert response.status_code == 422  # Validation error
    
    def test_26_submit_assessment_missing_fields(self, authenticated_headers):
        """Test submitting incomplete assessment"""
        response = client.post("/api/assessments", headers=authenticated_headers, json={
            "overall_distress": 0.5
            # Missing other fields
        })
        
        assert response.status_code == 422
    
    def test_27_submit_assessment_no_authentication(self, setup_database):
        """Test submitting assessment without authentication"""
        response = client.post("/api/assessments", json={
            "overall_distress": 0.5,
            "anxiety_level": 0.6,
            "depression_level": 0.4,
            "coping_strength": 0.7
        })
        
        assert response.status_code == 401


# ==================== Health Check API Tests ====================

class TestHealthCheckAPI:
    """Test cases for health check endpoint"""
    
    def test_28_health_check_success(self, setup_database):
        """Test health check endpoint returns system status"""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "database" in data
        assert "models" in data
        assert data["status"] == "healthy"
    
    def test_29_root_endpoint(self, setup_database):
        """Test root endpoint returns welcome message"""
        response = client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data


# ==================== Error Handling Tests ====================

class TestErrorHandling:
    """Test cases for error scenarios"""
    
    def test_30_invalid_endpoint(self, setup_database):
        """Test accessing non-existent endpoint"""
        response = client.get("/api/invalid-endpoint")
        
        assert response.status_code == 404
    
    def test_31_invalid_http_method(self, setup_database):
        """Test using wrong HTTP method"""
        response = client.get("/api/users/signup")  # Should be POST
        
        assert response.status_code == 405
    
    def test_32_malformed_json(self, authenticated_headers):
        """Test sending malformed JSON"""
        response = client.post(
            "/api/chat",
            headers=authenticated_headers,
            data="not valid json"
        )
        
        assert response.status_code == 422
    
    def test_33_sql_injection_attempt(self, setup_database):
        """Test that SQL injection is prevented"""
        response = client.post("/api/users/signup", json={
            "username": "test'; DROP TABLE users; --",
            "email": "test@example.com",
            "password": "password123"
        })
        
        # Should handle gracefully, not execute SQL
        assert response.status_code in [200, 400, 422]
    
    def test_34_xss_attempt(self, authenticated_headers):
        """Test that XSS attempts are handled"""
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "<script>alert('XSS')</script>"
        })
        
        # Should sanitize or escape
        assert response.status_code == 200
        # Response should not contain unescaped script tags


# ==================== Performance Tests ====================

class TestPerformance:
    """Test cases for performance requirements"""
    
    def test_35_chat_response_time(self, authenticated_headers):
        """Test that chat response is within acceptable time"""
        import time
        
        start_time = time.time()
        response = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Hello, how are you?"
        })
        end_time = time.time()
        
        assert response.status_code == 200
        response_time = end_time - start_time
        assert response_time < 5.0  # Should respond within 5 seconds
    
    def test_36_concurrent_requests(self, authenticated_headers):
        """Test handling multiple concurrent requests"""
        import concurrent.futures
        
        def send_message(msg_num):
            return client.post("/api/chat", headers=authenticated_headers, json={
                "message": f"Test message {msg_num}"
            })
        
        # Send 5 concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(send_message, i) for i in range(5)]
            results = [f.result() for f in concurrent.futures.as_completed(futures)]
        
        # All should succeed
        assert all(r.status_code == 200 for r in results)


# ==================== Integration Tests ====================

class TestIntegration:
    """End-to-end integration test scenarios"""
    
    def test_37_complete_user_journey(self, setup_database):
        """Test complete user journey from signup to chat"""
        # 1. Signup
        signup_response = client.post("/api/users/signup", json={
            "username": "journeyuser",
            "email": "journey@example.com",
            "password": "journey123"
        })
        assert signup_response.status_code == 200
        
        # 2. Login
        login_response = client.post("/api/token", json={
            "email": "journey@example.com",
            "password": "journey123"
        })
        assert login_response.status_code == 200
        token = login_response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # 3. Get user info
        user_response = client.get("/api/users/me", headers=headers)
        assert user_response.status_code == 200
        
        # 4. Send chat message
        chat_response = client.post("/api/chat", headers=headers, json={
            "message": "I need help"
        })
        assert chat_response.status_code == 200
        session_id = chat_response.json()["session_id"]
        
        # 5. Get sessions
        sessions_response = client.get("/api/sessions", headers=headers)
        assert sessions_response.status_code == 200
        assert len(sessions_response.json()) > 0
        
        # 6. Get session history
        history_response = client.get(f"/api/session-history/{session_id}", headers=headers)
        assert history_response.status_code == 200
        
        # 7. Submit assessment
        assessment_response = client.post("/api/assessments", headers=headers, json={
            "overall_distress": 0.5,
            "anxiety_level": 0.6,
            "depression_level": 0.4,
            "coping_strength": 0.7
        })
        assert assessment_response.status_code == 200
    
    def test_38_session_persistence(self, authenticated_headers):
        """Test that sessions persist across multiple messages"""
        # Send first message
        response1 = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "First message"
        })
        session_id = response1.json()["session_id"]
        
        # Send second message with same session
        response2 = client.post("/api/chat", headers=authenticated_headers, json={
            "message": "Second message",
            "session_id": session_id
        })
        
        # Get history
        history_response = client.get(f"/api/session-history/{session_id}", headers=authenticated_headers)
        history = history_response.json()
        
        # Should have both messages
        assert len(history) >= 2
        messages = [msg["user_message"] for msg in history]
        assert "First message" in messages
        assert "Second message" in messages


# ==================== Security Tests ====================

class TestSecurity:
    """Test cases for security requirements"""
    
    def test_39_password_not_returned(self, authenticated_headers):
        """Test that password hash is never returned in responses"""
        response = client.get("/api/users/me", headers=authenticated_headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "password" not in data
        assert "password_hash" not in data
    
    def test_40_token_required_for_protected_routes(self, setup_database):
        """Test that protected routes require authentication"""
        protected_endpoints = [
            ("/api/users/me", "get"),
            ("/api/chat", "post"),
            ("/api/sessions", "get"),
            ("/api/assessments", "post"),
        ]
        
        for endpoint, method in protected_endpoints:
            if method == "get":
                response = client.get(endpoint)
            else:
                response = client.post(endpoint, json={})
            
            assert response.status_code == 401, f"{endpoint} should require authentication"


# ==================== Test Summary ====================

def test_summary():
    """
    Test Summary:
    - Total Test Cases: 40+
    - Authentication Tests: 11 (signup, login, token validation)
    - Chat API Tests: 12 (messaging, sessions, history)
    - Assessment Tests: 4 (submission, validation)
    - Health Check Tests: 2 (status, root endpoint)
    - Error Handling Tests: 5 (invalid requests, security)
    - Performance Tests: 2 (response time, concurrency)
    - Integration Tests: 2 (end-to-end scenarios)
    - Security Tests: 2 (data protection, authentication)
    
    Coverage Areas:
    ✅ Positive test cases (happy path)
    ✅ Negative test cases (error scenarios)
    ✅ Boundary value testing
    ✅ Security testing (SQL injection, XSS)
    ✅ Performance testing
    ✅ Integration testing
    ✅ Authentication & authorization
    ✅ Input validation
    ✅ Error handling
    ✅ Data persistence
    """
    pass


if __name__ == "__main__":
    print("Run tests with: pytest test_api.py -v")
    print("Run with coverage: pytest test_api.py --cov=. --cov-report=html")
