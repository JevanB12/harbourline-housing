"""Settings for the Harbourline Policy Assistant.

Change values here rather than in the code, so that every change to the
model or its settings is visible in one place and can go through your
change control process.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# --- OpenRouter -------------------------------------------------------------

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
APP_TITLE = "Harbourline Policy Assistant (training)"

# TODO (Build Lead): pin the exact model ID from the instructor's approved
# list, in OpenRouter's "provider/model-name" format. Do not use a "latest"
# alias: the model behind it can change without warning, which would make
# your evaluation results meaningless.
MODEL_ID = "mistralai/mistral-small-2603"

# TODO (Evaluation Lead): the model used as the LLM judge in eval/run_eval.py.
# It can be the same as MODEL_ID, but a different model reduces the risk of
# the judge favouring its own answers.
JUDGE_MODEL_ID = "openai/gpt-5.6-luna"

TEMPERATURE = 0.2
MAX_TOKENS = 600

# --- Files ------------------------------------------------------------------

POLICY_DIR = ROOT / "data" / "policies"
SYSTEM_PROMPT_PATH = ROOT / "prompts" / "system_prompt.md"
LOG_DIR = ROOT / "logs"
EVAL_DIR = ROOT / "eval"
