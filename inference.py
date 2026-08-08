"""
Standalone inference script for testing models without API
"""

import argparse
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

from emotion_classifier import EmotionClassifier
from pfa_chatbot import PFAChatbot


def test_classifier():
    """Test emotion classifier."""
    print("\n" + "="*60)
    print("EMOTION CLASSIFIER TEST")
    print("="*60)
    
    try:
        classifier = EmotionClassifier("backend/models/classifier")
        
        test_texts = [
            "I'm feeling great and excited about life!",
            "I'm so sad and depressed, nothing seems to help.",
            "I'm angry about what happened to me.",
            "I'm anxious about my future.",
            "The weather is nice today.",
        ]
        
        for text in test_texts:
            result = classifier.predict(text)
            print(f"\nText: {text}")
            print(f"Distressed: {result['is_distressed']}")
            print(f"Score: {result['distress_score']:.3f}")
            print(f"Confidence: {result['confidence']:.3f}")
            print(f"Label: {result['label']}")
    
    except Exception as e:
        print(f"Error: {e}")
        print("Make sure to train the classifier first: python backend/train.py --train-classifier")


def test_chatbot():
    """Test PFA chatbot."""
    print("\n" + "="*60)
    print("PFA CHATBOT TEST")
    print("="*60)
    
    try:
        chatbot = PFAChatbot("backend/models/chatbot")
        
        test_inputs = [
            "I'm feeling very sad and hopeless about my future.",
            "I had a terrible experience today.",
            "I'm struggling with anxiety.",
            "Can you help me?",
        ]
        
        for user_input in test_inputs:
            result = chatbot.generate_response(user_input)
            print(f"\nUser: {result['user_input']}")
            print(f"Assistant: {result['response']}")
    
    except Exception as e:
        print(f"Error: {e}")
        print("Make sure to train the chatbot first: python backend/train.py --train-chatbot")


def interactive_classifier():
    """Interactive emotion classifier."""
    print("\n" + "="*60)
    print("INTERACTIVE EMOTION CLASSIFIER")
    print("="*60)
    print("Type 'exit' to quit\n")
    
    try:
        classifier = EmotionClassifier("backend/models/classifier")
        
        while True:
            text = input("Enter text to analyze: ").strip()
            if text.lower() == 'exit':
                break
            
            if text:
                result = classifier.predict(text)
                print(f"\nResult:")
                print(f"  Distressed: {result['is_distressed']}")
                print(f"  Score: {result['distress_score']:.3f}")
                print(f"  Label: {result['label']}\n")
    
    except KeyboardInterrupt:
        print("\nExiting...")
    except Exception as e:
        print(f"Error: {e}")


def interactive_chatbot():
    """Interactive PFA chatbot."""
    print("\n" + "="*60)
    print("INTERACTIVE PFA CHATBOT")
    print("="*60)
    print("Type 'exit' to quit\n")
    
    try:
        chatbot = PFAChatbot("backend/models/chatbot")
        
        while True:
            user_input = input("You: ").strip()
            if user_input.lower() == 'exit':
                break
            
            if user_input:
                result = chatbot.generate_response(user_input)
                print(f"Assistant: {result['response']}\n")
    
    except KeyboardInterrupt:
        print("\nExiting...")
    except Exception as e:
        print(f"Error: {e}")


def main():
    parser = argparse.ArgumentParser(
        description='Test emotion-aware psychological first aid models'
    )
    parser.add_argument(
        'mode',
        choices=['test-classifier', 'test-chatbot', 'classifier', 'chatbot'],
        help='Test mode'
    )
    
    args = parser.parse_args()
    
    if args.mode == 'test-classifier':
        test_classifier()
    elif args.mode == 'test-chatbot':
        test_chatbot()
    elif args.mode == 'classifier':
        interactive_classifier()
    elif args.mode == 'chatbot':
        interactive_chatbot()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("Emotion-Aware Psychological First Aid - Inference Tools\n")
        print("Usage:")
        print("  python inference.py test-classifier      - Test emotion classifier")
        print("  python inference.py test-chatbot         - Test PFA chatbot")
        print("  python inference.py classifier           - Interactive classifier")
        print("  python inference.py chatbot              - Interactive chatbot")
    else:
        main()
