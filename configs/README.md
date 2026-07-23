# Configuration

Runtime configuration is supplied through environment variables or a `.env` file
in the backend working directory. Copy `.env.example` to `backend/.env` for local
overrides. Secrets must not be committed to this directory.

`VIZMIND_LLM_PROVIDER` selects `ollama` or `nvidia`. NVIDIA credentials are read
only from `VIZMIND_NVIDIA_API_KEY`. Provider URLs, model names, and request timeout
are independently configurable; see `.env.example` for the complete set.
