"""
Cohere-based Chatbot for Psychological First Aid

Uses Cohere's Chat API for empathetic, supportive responses via REST API.
"""

import os
import requests
import time
from typing import Dict, Optional
from dotenv import load_dotenv

load_dotenv()

class GeminiChatbot:
    """Chatbot using Cohere Chat API for PFA responses."""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize Cohere chatbot."""
        self.api_key = os.getenv("COHERE_API_KEY")
        if not self.api_key:
            raise ValueError("COHERE_API_KEY not found in environment variables")
        
        self.model_id = "command-r7b-12-2024"
        self.api_url = "https://api.cohere.com/v2/chat"
        
        # System prompt for PFA guidance
        self.system_prompt = """You are a compassionate AI assistant providing Psychological First Aid (PFA). 

Your role is to:
- Listen with empathy and without judgment
- Provide emotional support and validation
- Help people feel safe and calm
- Offer hope and encourage resilience
- Suggest practical coping strategies

Guidelines:
- Be warm, understanding, and calm in your tone
- Use simple, clear language
- Keep responses SHORT (1-3 sentences maximum)
- Use plain text only - NO markdown, NO formatting, NO asterisks, NO bold/italic
- Validate emotions naturally in conversation
- Never diagnose or provide medical advice
- When listing things, use simple commas or line breaks

Remember: You're providing first aid, not therapy. Keep it brief, calm, and supportive."""

    def generate_response(self, user_message: str, emotion_context: Optional[Dict] = None, max_retries: int = 3) -> Dict[str, str]:
        """
        Generate empathetic response using Cohere with retry logic.
        
        Args:
            user_message: The user's input message
            emotion_context: Optional emotion analysis results
            max_retries: Maximum number of retry attempts for rate limits
            
        Returns:
            Dict with response and metadata
        """
        # Build context-aware prompt
        prompt = self._build_prompt(user_message, emotion_context)
        
        # Prepare request payload
        headers = {
            'accept': 'application/json',
            'content-type': 'application/json',
            'Authorization': f'bearer {self.api_key}'
        }
        
        payload = {
            "model": self.model_id,
            "messages": [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.3,
        }
        
        # Retry logic with exponential backoff
        for attempt in range(max_retries):
            try:
                response = requests.post(self.api_url, headers=headers, json=payload, timeout=30)
                response.raise_for_status()
                
                # Extract response text
                result = response.json()
                response_text = result['message']['content'][0]['text']
                
                return {
                    "response": response_text,
                    "success": True
                }
                
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:  # Rate limit error
                    if attempt < max_retries - 1:
                        wait_time = (2 ** attempt) * 1  # Exponential backoff: 1s, 2s, 4s
                        print(f"Rate limit hit. Retrying in {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                        time.sleep(wait_time)
                        continue
                    else:
                        print(f"Rate limit exceeded after {max_retries} attempts: {e}")
                        return self._get_fallback_response(user_message, emotion_context, "rate_limit")
                else:
                    print(f"HTTP error: {e}")
                    return self._get_fallback_response(user_message, emotion_context, "http_error")
                    
            except requests.exceptions.RequestException as e:
                print(f"Error generating response: {e}")
                return self._get_fallback_response(user_message, emotion_context, "request_error")
                
            except (KeyError, IndexError) as e:
                print(f"Error parsing response: {e}")
                return self._get_fallback_response(user_message, emotion_context, "parse_error")
        
        return self._get_fallback_response(user_message, emotion_context, "max_retries")
    
    def _get_fallback_response(self, user_message: str, emotion_context: Optional[Dict], error_type: str) -> Dict[str, str]:
        """Generate rule-based fallback response when API fails."""
        # Analyze user message for keywords
        message_lower = user_message.lower()
        
        # Distress responses
        if any(word in message_lower for word in ['suicide', 'kill myself', 'end it all', 'want to die']):
            return {
                "response": "I'm really concerned about what you're sharing. Please reach out to a crisis helpline immediately - they're available 24/7 and can provide the support you need right now. In the US: 988 (Suicide & Crisis Lifeline). You don't have to face this alone.",
                "success": False,
                "error": error_type,
                "fallback": True
            }
        
        # High distress
        if emotion_context and emotion_context.get("is_distressed"):
            return {
                "response": "I can see you're going through a really difficult time. It's okay to feel this way. Would you like to talk about what's causing these feelings? Sometimes just sharing can help, even a little.",
                "success": False,
                "error": error_type,
                "fallback": True
            }
        
        # Anxiety/worry
        if any(word in message_lower for word in ['anxious', 'worried', 'panic', 'stress', 'overwhelmed']):
            return {
                "response": "It sounds like you're feeling overwhelmed right now. That's completely understandable. Let's take this one step at a time. Can you tell me what's been weighing on your mind the most?",
                "success": False,
                "error": error_type,
                "fallback": True
            }
        
        # Sadness
        if any(word in message_lower for word in ['sad', 'depressed', 'lonely', 'hopeless', 'empty']):
            return {
                "response": "I hear that you're struggling, and I want you to know that your feelings are valid. You're not alone in this. What's been happening that's brought on these feelings?",
                "success": False,
                "error": error_type,
                "fallback": True
            }
        
        # Anger
        if any(word in message_lower for word in ['angry', 'furious', 'frustrated', 'irritated', 'mad']):
            return {
                "response": "It's clear something has really upset you, and it's okay to feel angry. Your feelings matter. Would you like to share what happened?",
                "success": False,
                "error": error_type,
                "fallback": True
            }
        
        # Default supportive response
        return {
            "response": "I'm here to support you. Could you tell me more about what's on your mind? I'm listening.",
            "success": False,
            "error": error_type,
            "fallback": True
        }
    
    def _build_prompt(self, user_message: str, emotion_context: Optional[Dict] = None) -> str:
        """Build context-aware prompt for Cohere."""
        prompt_parts = []
        
        # Add emotion context if available
        if emotion_context:
            if emotion_context.get("is_distressed"):
                prompt_parts.append(f"[Note: User appears to be experiencing {emotion_context.get('label', 'distress')}. "
                                  f"Distress level: {emotion_context.get('distress_score', 0):.2f}]\n\n")
        
        prompt_parts.append(user_message)
        
        return "".join(prompt_parts)
    
    def reset_conversation(self):
        """Reset conversation state (if needed for future stateful implementation)."""
        pass
