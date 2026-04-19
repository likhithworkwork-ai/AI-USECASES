from __future__ import annotations

import ast
import json
import os
import re
from typing import Any, Dict, Optional

from dotenv import load_dotenv

load_dotenv()


class GeminiClient:
    def __init__(self, model_name: Optional[str] = None) -> None:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in environment variables.")

        self.model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self._api_key = api_key

        try:
            from google import genai as new_genai  # type: ignore
        except Exception as exc:
            raise RuntimeError(
                "google-genai is required. Install dependencies from req.txt."
            ) from exc

        self._genai_client = new_genai.Client(api_key=api_key)

    def complete(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
    ) -> str:
        # Keep it robust across SDK changes by folding system instruction into the prompt.
        combined = prompt
        if system_instruction:
            combined = f"SYSTEM:\n{system_instruction}\n\nUSER:\n{prompt}"

        # Try common call shapes.
        try:
            resp = self._genai_client.models.generate_content(
                model=self.model_name,
                contents=combined,
                config={"temperature": temperature},
            )
        except TypeError:
            resp = self._genai_client.models.generate_content(
                model=self.model_name,
                contents=combined,
            )

        text = getattr(resp, "text", None)
        if text is None:
            text = str(resp)
        return str(text).strip()

    def complete_json(
        self,
        prompt: str,
        schema_hint: str = "",
        system_instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        full_prompt = prompt
        if schema_hint:
            full_prompt = (
                f"{prompt}\n\nReturn ONLY valid JSON. Follow this schema hint:\n{schema_hint}"
            )

        combined = full_prompt
        if system_instruction:
            combined = f"SYSTEM:\n{system_instruction}\n\nUSER:\n{full_prompt}"

        try:
            resp = self._genai_client.models.generate_content(
                model=self.model_name,
                contents=combined,
                config={
                    "temperature": 0.0,
                    "response_mime_type": "application/json",
                },
            )
            raw = str(getattr(resp, "text", "") or "").strip()
        except TypeError:
            raw = self.complete(
                full_prompt,
                system_instruction=system_instruction,
                temperature=0.0,
            )

        return self._parse_jsonish(raw)

    def _parse_jsonish(self, raw: str) -> Dict[str, Any]:
        raw = (raw or "").strip()
        if not raw:
            raise ValueError("Model returned empty content instead of JSON.")

        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw, re.IGNORECASE)
        if fence_match:
            fenced = fence_match.group(1).strip()
            try:
                data = json.loads(fenced)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                raw = fenced

        for match in re.finditer(r"\{[\s\S]*?\}", raw):
            candidate = match.group(0).strip()
            try:
                data = json.loads(candidate)
                if isinstance(data, dict):
                    return data
            except json.JSONDecodeError:
                continue

        try:
            data = ast.literal_eval(raw)
            if isinstance(data, dict):
                return data
        except (SyntaxError, ValueError):
            pass

        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            candidate = match.group(0).strip()
            try:
                data = ast.literal_eval(candidate)
                if isinstance(data, dict):
                    return data
            except (SyntaxError, ValueError):
                pass

        raise ValueError(f"Model did not return valid JSON:\n{raw}")
