"""
Fine-tune GPT-2 on the EmpatheticDialogues dataset to create a PFA-style chatbot.

The script builds simple prompts from the dataset and fine-tunes a small GPT-2.
Save the model to `models/chatbot`.

Notes:
- Fine-tuning GPT-2 on full dataset requires time/GPU. Adjust `num_train_epochs`.
"""
from datasets import load_dataset
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    Trainer,
    TrainingArguments,
    DataCollatorForLanguageModeling,
)
import os

MODEL_NAME = "gpt2"
OUTPUT_DIR = "models/chatbot"


def build_examples(example):
    # Empathetic Dialogues provides 'context' (a short description) and a 'utterances' list.
    # We'll build a prompt with context and previous utterances and ask the model to predict the last reply.
    context = example.get("context", "")
    # utterances is a list of turns in that conversation; we join them and keep last as target
    utts = example.get("utterances", [])
    if not utts:
        return {"input_text": "", "target_text": ""}
    # Use all but last as dialogue history
    history = "\n".join([f"Speaker{i%2+1}: {u}" for i, u in enumerate(utts[:-1])])
    prompt = f"Context: {context}\n{history}\nSpeaker{(len(utts)-1)%2+1}:"
    target = utts[-1]
    full = prompt + " " + target
    return {"text": full}


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print("Loading EmpatheticDialogues dataset...")
    ds = load_dataset("empathetic_dialogues")

    ds = ds.map(build_examples, remove_columns=ds["train"].column_names)

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    tokenizer.pad_token = tokenizer.eos_token

    def tokenize(batch):
        return tokenizer(batch["text"], truncation=True, padding=True, max_length=256)

    tokenized = ds.map(tokenize, batched=True)

    model = AutoModelForCausalLM.from_pretrained(MODEL_NAME)

    data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False)

    args = TrainingArguments(
        output_dir=OUTPUT_DIR,
        evaluation_strategy="epoch",
        save_strategy="epoch",
        learning_rate=5e-5,
        per_device_train_batch_size=4,
        per_device_eval_batch_size=4,
        num_train_epochs=1,
        weight_decay=0.01,
        save_total_limit=2,
        fp16=False,
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["validation"],
        tokenizer=tokenizer,
        data_collator=data_collator,
    )

    trainer.train()

    trainer.save_model(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)


if __name__ == "__main__":
    main()
