from __future__ import annotations

import os
from typing import Optional


def get_openai_api_key() -> Optional[str]:
    """
    Prefer Streamlit secrets when running in Streamlit, otherwise fall back to env vars.

    Never hardcode secrets in the repo.
    """

    # Streamlit secrets (local: .streamlit/secrets.toml; cloud: set via UI)
    try:
        import streamlit as st  # type: ignore

        key = None
        try:
            key = st.secrets.get("OPENAI_API_KEY")  # type: ignore[attr-defined]
        except Exception:
            key = None

        if key:
            return str(key)
    except Exception:
        # Not running under Streamlit (or Streamlit unavailable).
        pass

    # Environment variable fallback (common in local/dev and some deployments)
    return os.getenv("OPENAI_API_KEY")

