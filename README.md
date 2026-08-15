# Multi-provider LLM comparison runner

This project sends the same prompts to three providers and stores the responses for comparison:

- ChatGPT / OpenAI (default model: gpt-5.4-2026-03-05)
- Sarvam (model: sarvam-105b)
- A third provider slot for Sabia (default model: sabia-4-thinking) or any other OpenAI-compatible endpoint

## Setup

1. Create a virtual environment (optional but recommended).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy [.env.example](.env.example) to `.env` and fill in your API keys.

## Run

```bash
python compare_llms.py
```

You can also target specific providers:

```bash
python compare_llms.py chatgpt sarvam sabiya
```

## Output

Responses are written to the [results/](results) folder in a timestamped subfolder as `summary.json`.

## Post-experiment analysis

After a valid experimental run set is complete, use the analysis pipeline:

```bash
python -m analysis.run_analysis --stage validate
python -m analysis.run_analysis --stage prepare-review
python -m analysis.run_analysis --stage final
```

This validates the collected outputs, creates review workbooks, and generates summary tables and figures from the result JSON files.

## Notes

- For Sarvam, the script uses the documented `api-subscription-key` header and the `https://api.sarvam.ai/v1/chat/completions` endpoint.
- For the third provider, the script uses an OpenAI-compatible chat-completions endpoint. If your Sabia endpoint uses a different schema, you can adapt the `call_provider` function in [compare_llms.py](compare_llms.py).
