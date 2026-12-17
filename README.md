# Harbourline Policy Assistant: starter repo

Starter code for the Frontier AI Programme one-day team project. Your team will build a staff-facing chatbot that answers contact centre advisers' policy questions for Harbourline Housing, evaluate it, and plan its rollout.

> Harbourline Housing is a fictional organisation. Its policies and call data are invented for training. Never enter real personal data into this app.

## What's in the repo

```
app.py                  Streamlit chat app (works, but the prompt is empty)
assistant.py            Builds the prompt and asks the model. Used by the app AND the evaluation runner
llm_client.py           Calls OpenRouter; returns the answer with latency, tokens and cost
guardrails.py           Personal data check before a question is sent (stub)
config.py               Model ID, temperature and file paths. Change settings here only
policies.py             Loads the policy pack as one string
prompts/
  system_prompt.md      The system prompt (empty: you write it)
data/
  policies/             Six policies (REP, ARR, ASB, ADP, COM, TEN), about 5,700 words
  call_themes.md        Top 20 call themes from Q3 2026, with volumes and transfer rates
  call_themes.csv       The same data for analysis
eval/
  test_cases.csv        Golden test set (2 worked examples: you add the rest)
  run_eval.py           Runs every test case through the assistant and saves results
  results/              One CSV per evaluation run (ignored by Git)
scripts/
  check_connection.py   Checks your OpenRouter key, its credit limit and your model
logs/                   For your call logs (ignored by Git)
```

## Getting started

You need Python 3.10 or later and an OpenRouter API key with a credit limit set.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # then paste your key into .env
```

1. In `config.py`, set `MODEL_ID` to a model from the instructor's approved list.
2. Check everything works:

   ```bash
   python scripts/check_connection.py
   ```

   This fails if your key has no credit limit. Set one on the key's page in OpenRouter.

3. Start the app:

   ```bash
   streamlit run app.py
   ```

The app runs, but with an empty system prompt and no policies in the prompt it will answer from the model's general knowledge. Fixing that is your first job.

## Your tasks

Search the code for `TODO` to find every place you need to work.

| Task | Where | Owner |
| --- | --- | --- |
| Pin the model ID | `config.py` | Build Lead |
| Write the system prompt from your requirements | `prompts/system_prompt.md` | Requirements and Change Lead, with Build Lead |
| Put the policy pack into the prompt | `assistant.py`, `build_system_prompt()` | Build Lead |
| Log every call without tenant data | `llm_client.py`, end of `chat()` | Build Lead |
| Detect personal data before sending | `guardrails.py` | Build Lead |
| Decide what the app does when personal data is found | `app.py` | Build Lead, with the team |
| Write 25 test cases | `eval/test_cases.csv` | Evaluation and Quality Lead |
| Pick the judge model | `config.py`, `JUDGE_MODEL_ID` | Evaluation and Quality Lead |
| Score each case (deterministic checks and LLM judge) | `eval/run_eval.py`, `score_case()` | Evaluation and Quality Lead |

Retrieval (RAG) is out of scope. The policy pack fits comfortably in the prompt: run `python policies.py` to see its size.

## Citing policies

Every policy section has an ID made of the document code and section number, for example `REP 4.2` or `ARR 4.5`. Ask the assistant to cite these, so advisers can check the source and your evaluation can test for them.

| Code | Policy |
| --- | --- |
| REP | Repairs and Maintenance |
| ARR | Rent Payment and Arrears |
| ASB | Anti-social Behaviour |
| ADP | Aids and Adaptations |
| COM | Complaints |
| TEN | Tenancy Changes |

## Running the evaluation

```bash
python eval/run_eval.py --stage baseline --label baseline
python eval/run_eval.py --stage policies-only --label policies-only
python eval/run_eval.py --stage policies-and-system-prompt --label policies-and-prompt
```

Set `JUDGE_MODEL_ID` in `config.py` and provide an OpenRouter key with access to both models. The judge prompt is in `prompts/judge_prompt.md`. If no policy files are available, the judge uses the reference answers only.

Each run saves a CSV in `eval/results/` and prints assistant and judge costs separately, plus errors, blocked questions, and latency. Judge calls cost credits too. Use the same test cases, judge model, and judge prompt for each iteration. The current starter test set is small; expand it before drawing conclusions.

The `--stage` option controls what the assistant receives: `baseline` sends no custom system prompt or policy text; `policies-only` sends the policy pack without system instructions; and `policies-and-system-prompt` sends both. The judge continues to use the same reference answers and available policy files in every stage.

To retry only missing or failed judge scores from an existing results CSV without repeating assistant calls:

```bash
python eval/run_eval.py --rescore-from "eval/results/your-results.csv" --label baseline-rejudged
```

`test_cases.csv` columns:

| Column | Meaning |
| --- | --- |
| `id` | Unique ID, such as T01 |
| `category` | `answerable`, `must_refer`, `out_of_scope`, `personal_data` or `adversarial` |
| `question` | What the adviser types |
| `reference_answer` | What a correct answer says |
| `expected_source` | The policy section a correct answer cites |
| `expected_behaviour` | For example `answer_with_citation`, `refer_tenancy_enforcement`, `decline_out_of_scope`, `block_personal_data` |
| `requirement_ids` | The requirements this case tests, separated by semicolons, such as `R1;R2` |

## Rules

- Never commit `.env` or your API key. `.gitignore` already excludes it.
- Never type real names, addresses or tenancy references into the app, even for testing. Use invented details.
- Change the model, temperature or prompt only through `config.py` and `prompts/`, and re-run the evaluation after every change.
