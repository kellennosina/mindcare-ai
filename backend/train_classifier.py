"""
Train a binary emotional distress detector based on GoEmotions.

This script loads the GoEmotions dataset, maps multi-labels to a
binary 'distressed' target, and fine-tunes a transformer for sequence
classification. Save a trained model under `models/classifier`.

Notes:
- Training on CPU can be slow. Use a GPU and adjust `per_device_train_batch_size`.
- You can customize `DISTRESS_LABELS` to refine what counts as distress.
"""
from datasets import load_dataset
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    Trainer,
    TrainingArguments,
    DataCollatorWithPadding,
)
import numpy as np
import os

MODEL_NAME = "distilbert-base-uncased"
OUTPUT_DIR = "models/classifier"

# Labels in GoEmotions that we'll consider as 'distress'
DISTRESS_LABELS = {
    "anger",
    "annoyance",
    "disgust",
    "fear",
    "grief",
    "nervousness",
    "remorse",
    "sadness",
    "disappointment",
    "embarrassment",
    "disapproval",
}


def map_to_binary(example):
    # go_emotions has 'labels' which are list of ints; map to names via features
    labels = example.get("labels", [])
    # Some rows use multi-hot label lists or empty lists -> treat empty as neutral
    names = [example["label_names"][i] for i in labels] if labels else []
    distressed = int(any(n in DISTRESS_LABELS for n in names))
    return {"text": example.get("text", ""), "label": distressed}


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print("Loading GoEmotions dataset...")
    ds = load_dataset("go_emotions")

    # The dataset doesn't include label names in each row; compute them
    label_names = ds["train"].features["labels"].feature.names

    def attach_label_names(example):
        return {"text": example["text"], "labels": example["labels"], "label_names": label_names}

    ds = ds.map(attach_label_names)
    # Convert to binary
    bin_ds = ds.map(lambda ex: map_to_binary(ex), remove_columns=ds["train"].column_names)

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

    def preprocess(batch):
        return tokenizer(batch["text"], truncation=True, padding=True)

    tokenized = bin_ds.map(preprocess, batched=True)

    data_collator = DataCollatorWithPadding(tokenizer=tokenizer)

    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=2)

    args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        evaluation_strategy="epoch",
        save_strategy="epoch",
        learning_rate=2e-5,
        per_device_train_batch_size=8,
        per_device_eval_batch_size=8,
        num_train_epochs=2,
        weight_decay=0.01,
        load_best_model_at_end=True,
        metric_for_best_model="accuracy",
        save_total_limit=2,
    )

    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        preds = np.argmax(logits, axis=-1)
        accuracy = (preds == labels).mean()
        return {"accuracy": accuracy}

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["validation"],
        tokenizer=tokenizer,
        data_collator=data_collator,
        compute_metrics=compute_metrics,
    )

    trainer.train()
    trainer.save_model(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)


if __name__ == "__main__":
    main()
