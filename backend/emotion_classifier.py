"""
BERT-based Emotional Distress Classifier - Inference Only

This module provides inference capabilities for the emotion classifier.
Training is done separately via the training/Model_Training.ipynb notebook.
"""

import os
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import json

# Configuration
OUTPUT_DIR = "models/classifier"
MAX_LENGTH = 512


class EmotionClassifier:
    """Inference wrapper for emotion classifier."""
    
    def __init__(self, model_path=OUTPUT_DIR):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_path)
        self.model.to(self.device)
        self.model.eval()
        
        # Load config
        config_path = os.path.join(model_path, "config.json")
        if os.path.exists(config_path):
            with open(config_path, "r") as f:
                self.config = json.load(f)
        else:
            self.config = {}
    
    def predict(self, text: str) -> dict:
        """
        Predict emotional distress for given text.
        
        Args:
            text: Input text to analyze
            
        Returns:
            Dictionary with prediction results
        """
        inputs = self.tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=MAX_LENGTH,
            padding="max_length",
        ).to(self.device)
        
        with torch.no_grad():
            outputs = self.model(**inputs)
            logits = outputs.logits
            probabilities = torch.softmax(logits, dim=-1)[0]
            prediction = logits.argmax(dim=-1).item()
        
        return {
            "text": text,
            "is_distressed": bool(prediction),
            "distress_score": float(probabilities[1]),
            "confidence": float(max(probabilities)),
            "label": "distressed" if prediction else "not_distressed",
        }
    
    def predict_batch(self, texts: list) -> list:
        """Predict for multiple texts."""
        return [self.predict(text) for text in texts]
