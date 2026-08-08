"""
PFA-GPT: Psychological First Aid Chatbot

This module implements a fine-tuned GPT-2 model for psychological first aid
responses based on empathetic dialogue. It's trained on the EmpatheticDialogues
dataset with prompts designed to generate supportive, empathetic responses.
"""

import os
import torch
import json
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    Trainer,
    TrainingArguments,
    DataCollatorForLanguageModeling,
    TextGenerationPipeline,
)

import numpy as np

# Configuration
MODEL_NAME = "gpt2"
OUTPUT_DIR = "models/chatbot"
MAX_LENGTH = 512

# PFA principles for response guidance
PFA_PRINCIPLES = {
    "Presence": "Be present and listen without judgment.",
    "Safety": "Ensure immediate and ongoing safety.",
    "Stabilization": "Help the person regain emotional stability.",
    "Connection": "Connect with available social support.",
    "Hope": "Instill hope and resilience.",
    "Practical Help": "Offer practical and concrete assistance.",
}


def build_pfa_prompt_dataset():
    """
    Build a dataset with PFA-guided prompts and responses.
    Uses EmpatheticDialogues as the base.
    """
    print("Loading EmpatheticDialogues dataset...")
    ds = load_dataset("empathetic_dialogues")
    
    def build_examples(example):
        """Build conversation examples with PFA context."""
        context = example.get("context", "")
        utterances = example.get("utterances", [])
        
        if not utterances or len(utterances) < 2:
            return {"text": ""}
        
        # Build conversation with context
        history = []
        for i, utt in enumerate(utterances[:-1]):
            speaker = "User" if i % 2 == 0 else "Assistant"
            history.append(f"{speaker}: {utt}")
        
        # Create prompt
        prompt = f"Context: {context}\n" + "\n".join(history) + "\nAssistant:"
        target = utterances[-1]
        full_text = prompt + " " + target + " [END]"
        
        return {"text": full_text}
    
    ds = ds.map(build_examples, remove_columns=ds["train"].column_names)
    
    # Filter empty texts
    ds = ds.filter(lambda x: len(x["text"]) > 10)
    
    return ds


def tokenize_function(examples, tokenizer):
    """Tokenize conversation examples."""
    return tokenizer(
        examples["text"],
        truncation=True,
        max_length=MAX_LENGTH,
    )


def train_pfa_chatbot(num_epochs=3, batch_size=8, learning_rate=5e-5):
    """
    Train GPT-2 based PFA chatbot.
    
    Args:
        num_epochs: Number of training epochs
        batch_size: Batch size for training
        learning_rate: Learning rate for optimizer
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    print("Building dataset...")
    ds = build_pfa_prompt_dataset()
    
    # Split dataset
    split_ds = ds["train"].train_test_split(test_size=0.1)
    train_dataset = split_ds["train"]
    eval_dataset = split_ds["test"]
    
    print(f"Training samples: {len(train_dataset)}")
    print(f"Evaluation samples: {len(eval_dataset)}")
    
    # Load tokenizer and model
    print(f"Loading tokenizer and model: {MODEL_NAME}")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(MODEL_NAME)
    
    # Tokenize datasets
    print("Tokenizing datasets...")
    tokenized_train = train_dataset.map(
        lambda x: tokenize_function({"text": [x["text"]]}, tokenizer),
        batched=True,
    )
    tokenized_eval = eval_dataset.map(
        lambda x: tokenize_function({"text": [x["text"]]}, tokenizer),
        batched=True,
    )
    
    # Training arguments
    training_args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        overwrite_output_dir=True,
        num_train_epochs=num_epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        warmup_steps=500,
        weight_decay=0.01,
        logging_dir="logs",
        logging_steps=100,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        learning_rate=learning_rate,
    )
    
    # Data collator
    data_collator = DataCollatorForLanguageModeling(
        tokenizer=tokenizer,
        mlm=False,
    )
    
    # Trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized_train,
        eval_dataset=tokenized_eval,
        data_collator=data_collator,
    )
    
    # Train
    print("Training model...")
    trainer.train()
    
    # Save model
    print(f"Saving model to {OUTPUT_DIR}")
    model.save_pretrained(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)
    
    # Save config
    config = {
        "model_name": MODEL_NAME,
        "max_length": MAX_LENGTH,
        "pfa_principles": PFA_PRINCIPLES,
    }
    
    with open(os.path.join(OUTPUT_DIR, "config.json"), "w") as f:
        json.dump(config, f, indent=2)
    
    print("Training complete!")
    return model, tokenizer


class PFAChatbot:
    """Inference wrapper for PFA chatbot."""
    
    def __init__(self, model_path=OUTPUT_DIR):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(model_path)
        self.model.to(self.device)
        self.model.eval()
        
        # Load config
        config_path = os.path.join(model_path, "config.json")
        if os.path.exists(config_path):
            with open(config_path, "r") as f:
                self.config = json.load(f)
        else:
            self.config = {}
        
        self.conversation_history = []
        self.pfa_principles = self.config.get("pfa_principles", PFA_PRINCIPLES)
    
    def generate_response(
        self,
        user_input: str,
        max_length: int = 150,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> dict:
        """
        Generate PFA-guided response to user input.
        
        Args:
            user_input: User's message
            max_length: Maximum length of generated response
            temperature: Sampling temperature (lower = more deterministic)
            top_p: Nucleus sampling parameter
            
        Returns:
            Dictionary with response and metadata
        """
        # Build prompt with context
        context = "I'm here to provide psychological first aid and support.\n"
        if self.conversation_history:
            recent_history = self.conversation_history[-2:]
            for speaker, text in recent_history:
                context += f"{speaker}: {text}\n"
        
        prompt = f"{context}User: {user_input}\nAssistant:"
        
        # Tokenize
        inputs = self.tokenizer(
            prompt,
            return_tensors="pt",
        ).to(self.device)
        
        # Generate
        with torch.no_grad():
            output_ids = self.model.generate(
                inputs.input_ids,
                max_length=len(inputs.input_ids[0]) + max_length,
                temperature=temperature,
                top_p=top_p,
                top_k=50,
                do_sample=True,
                pad_token_id=self.tokenizer.eos_token_id,
                no_repeat_ngram_size=2,
            )
        
        # Decode response
        full_response = self.tokenizer.decode(
            output_ids[0],
            skip_special_tokens=True,
        )
        
        # Extract assistant response
        if "Assistant:" in full_response:
            response = full_response.split("Assistant:")[-1].strip()
        else:
            response = full_response.strip()
        
        # Clean up response
        if "[END]" in response:
            response = response.split("[END]")[0].strip()
        
        # Limit response length
        if len(response) > max_length * 4:
            response = response[:max_length * 4] + "..."
        
        # Add to history
        self.conversation_history.append(("User", user_input))
        self.conversation_history.append(("Assistant", response))
        
        # Keep only last 10 exchanges
        if len(self.conversation_history) > 20:
            self.conversation_history = self.conversation_history[-20:]
        
        return {
            "response": response,
            "user_input": user_input,
            "pfa_context": list(self.pfa_principles.keys()),
            "confidence": 0.85,  # Placeholder
        }
    
    def reset_conversation(self):
        """Reset conversation history."""
        self.conversation_history = []
    
    def get_conversation_history(self) -> list:
        """Get current conversation history."""
        return self.conversation_history


if __name__ == "__main__":
    # Train the model
    model, tokenizer = train_pfa_chatbot()
    
    # Test inference
    chatbot = PFAChatbot()
    
    test_inputs = [
        "I'm feeling very sad and hopeless about my future.",
        "I had a terrible experience today.",
        "I'm struggling with anxiety.",
    ]
    
    print("\n=== Testing Chatbot ===")
    for user_input in test_inputs:
        result = chatbot.generate_response(user_input)
        print(f"User: {result['user_input']}")
        print(f"Assistant: {result['response']}\n")
