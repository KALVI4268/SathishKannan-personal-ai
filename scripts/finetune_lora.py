import argparse
import json
from pathlib import Path

import psutil


def resource_check() -> dict:
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(str(Path.cwd()))
    ram_gb = memory.total / (1024**3)
    disk_free_gb = disk.free / (1024**3)
    return {
        "ram_gb": round(ram_gb, 2),
        "disk_free_gb": round(disk_free_gb, 2),
        "recommended": ram_gb >= 16 and disk_free_gb >= 20,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--base-model", default="qwen2.5:0.5b")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    if not args.confirm:
        raise SystemExit("Explicit --confirm is required before training.")
    data_path = Path(args.data)
    if not data_path.is_file():
        raise SystemExit("Dataset JSONL file not found.")
    with data_path.open(encoding="utf-8") as handle:
        first = json.loads(handle.readline())
    if "text" not in first:
        raise SystemExit("Each dataset row must contain a text field.")
    resources = resource_check()
    if not resources["recommended"]:
        raise SystemExit(f"LoRA research is recommended with at least 16 GB RAM and 20 GB free disk. Detected: {resources}")
    try:
        import torch
        from datasets import load_dataset
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments
    except ImportError as error:
        raise SystemExit("Install optional training dependencies from requirements-training.txt.") from error
    dataset = load_dataset("json", data_files=str(data_path))["train"]
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    def tokenize(batch):
        return tokenizer(batch["text"], truncation=True, max_length=args.max_length)

    tokenized = dataset.map(tokenize, batched=True, remove_columns=dataset.column_names)
    model = AutoModelForCausalLM.from_pretrained(args.base_model, torch_dtype="auto")
    model.config.use_cache = False
    model = get_peft_model(
        model,
        LoraConfig(
            r=8,
            lora_alpha=16,
            target_modules=["q_proj", "v_proj"],
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
        ),
    )
    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=args.output_dir,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=4,
            num_train_epochs=args.epochs,
            learning_rate=args.learning_rate,
            fp16=torch.cuda.is_available(),
            logging_steps=10,
            save_steps=50,
            report_to=[],
        ),
        train_dataset=tokenized,
    )
    trainer.train()
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)


if __name__ == "__main__":
    main()
