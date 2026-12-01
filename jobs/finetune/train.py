"""PEFT/QLoRA training entrypoint; run on Colab/Kaggle or a suitable local GPU."""

import argparse
import json
import subprocess
from pathlib import Path

import yaml
from datasets import Dataset
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, TrainingArguments
from trl import SFTTrainer

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "config/finetune.yaml")
    parser.add_argument("--gguf-dir", type=Path, default=ROOT / "artifacts/gguf")
    args = parser.parse_args()
    cfg = yaml.safe_load(args.config.read_text())
    rows = [json.loads(line) for line in args.data.read_text().splitlines() if line.strip()]
    # Checked rows are reserved for the independent hand-reviewed comparison set.
    train = [row for row in rows if row["split"] == "train" and not row.get("checked")]
    valid = [row for row in rows if row["split"] == "validation" and not row.get("checked")]
    if not train or not valid:
        raise SystemExit("need both idea-separated train and validation splits")
    missing_levels = {
        dimension: sorted(
            set(range(6))
            - {row["label"]["score"] for row in train if row["dimension"] == dimension}
        )
        for dimension in {row["dimension"] for row in train}
    }
    missing_levels = {dimension: levels for dimension, levels in missing_levels.items() if levels}
    if missing_levels:
        raise SystemExit(f"training data is missing score levels: {missing_levels}")
    missing_levels = {
        dimension: sorted(
            set(range(6))
            - {row["label"]["score"] for row in train if row["dimension"] == dimension}
        )
        for dimension in {row["dimension"] for row in train}
    }
    missing_levels = {dimension: levels for dimension, levels in missing_levels.items() if levels}
    if missing_levels:
        raise SystemExit(f"training data is missing score levels: {missing_levels}")
    tokenizer = AutoTokenizer.from_pretrained(cfg["base_model"])
    tokenizer.pad_token = tokenizer.eos_token

    def format_row(row):
        return {
            "text": tokenizer.apply_chat_template(
                [
                    {"role": "user", "content": json.dumps(row["input"], ensure_ascii=False)},
                    {"role": "assistant", "content": json.dumps(row["label"], ensure_ascii=False)},
                ],
                tokenize=False,
            )
        }

    train_ds = Dataset.from_list([format_row(r) for r in train])
    eval_ds = Dataset.from_list([format_row(r) for r in valid])
    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype="bfloat16",
        bnb_4bit_use_double_quant=True,
    )
    base = AutoModelForCausalLM.from_pretrained(
        cfg["base_model"], quantization_config=quant, device_map="auto"
    )
    base = prepare_model_for_kbit_training(base)
    model = get_peft_model(
        base,
        LoraConfig(
            r=cfg["rank"],
            lora_alpha=cfg["alpha"],
            lora_dropout=cfg["dropout"],
            task_type="CAUSAL_LM",
            target_modules=[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
            ],
        ),
    )
    output = ROOT / cfg["output_dir"]
    output.mkdir(parents=True, exist_ok=True)
    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        args=TrainingArguments(
            output_dir=str(output),
            learning_rate=cfg["learning_rate"],
            num_train_epochs=cfg["epochs"],
            per_device_train_batch_size=cfg["batch_size"],
            gradient_accumulation_steps=cfg["gradient_accumulation_steps"],
            eval_strategy="epoch",
            save_strategy="epoch",
            logging_steps=10,
            report_to="none",
            bf16=cfg["bf16"],
        ),
        train_dataset=train_ds,
        eval_dataset=eval_ds,
        dataset_text_field="text",
        max_seq_length=cfg["max_seq_length"],
    )
    result = trainer.train()
    metrics = trainer.evaluate()
    (output / "metrics.json").write_text(
        json.dumps({"train_loss": result.training_loss, "validation": metrics}, indent=2)
    )
    adapter = output / "adapter"
    trainer.model.save_pretrained(adapter)
    tokenizer.save_pretrained(adapter)
    merged = AutoModelForCausalLM.from_pretrained(
        cfg["base_model"], torch_dtype="bfloat16", device_map="cpu"
    )
    merged = PeftModel.from_pretrained(merged, adapter).merge_and_unload()
    merged_dir = output / "merged"
    merged.save_pretrained(merged_dir, safe_serialization=True)
    tokenizer.save_pretrained(merged_dir)
    args.gguf_dir.mkdir(parents=True, exist_ok=True)
    converter = Path("llama.cpp/convert_hf_to_gguf.py")
    if not converter.exists():
        raise SystemExit("clone llama.cpp and install its requirements before GGUF export")
    subprocess.run(
        [
            "python",
            str(converter),
            str(merged_dir),
            "--outfile",
            str(args.gguf_dir / "scorer-f16.gguf"),
            "--outtype",
            "f16",
        ],
        check=True,
    )
    subprocess.run(
        [
            "llama-quantize",
            str(args.gguf_dir / "scorer-f16.gguf"),
            str(args.gguf_dir / "scorer-q4_k_m.gguf"),
            cfg["gguf_quantization"],
        ],
        check=True,
    )
    print(
        f"training complete; measured validation loss: {metrics.get('eval_loss')}; publish {args.gguf_dir} as a versioned release asset"
    )


if __name__ == "__main__":
    main()
