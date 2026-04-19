import re
import json
import time
from typing import List, Tuple, Dict
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain_core.prompts import ChatPromptTemplate


class OptimizationAgent:
    def __init__(self, hf_key: str):
        # Strategy 1: CTE-based optimization
        self.strategy1_prompt = ChatPromptTemplate.from_template(
            """
You are a SQL optimization specialist focused on readability and CTEs.

Rewrite this legacy SQL using Common Table Expressions (CTEs) to break it into logical steps.
- Use WITH clauses to create intermediate results
- Each CTE should represent a meaningful data transformation
- Keep the final SELECT simple and readable
- Do NOT use window functions or advanced syntax unless absolutely necessary

Legacy SQL:
{legacy_sql}

Return ONLY the optimized SQL with CTEs. No explanations.
"""
        )

        # Strategy 2: Window functions + JOIN optimization
        self.strategy2_prompt = ChatPromptTemplate.from_template(
            """
You are a SQL performance engineer focused on window functions and JOINs.

Rewrite this legacy SQL to use window functions and optimized JOINs.
- Replace self-joins with ROW_NUMBER(), RANK(), or other window functions
- Optimize JOIN order for execution efficiency
- Use explicit JOIN syntax
- Add WHERE conditions early to filter data
- Do NOT use CTEs - focus on efficient JOINs and window functions

Legacy SQL:
{legacy_sql}

Return ONLY the optimized SQL. No explanations.
"""
        )

        # Strategy 3: Subquery elimination + Materialization
        self.strategy3_prompt = ChatPromptTemplate.from_template(
            """
You are a SQL optimization expert focused on subquery elimination.

Rewrite this legacy SQL by eliminating nested subqueries where possible.
- Use INNER JOIN or LEFT JOIN instead of subqueries
- Use UNION/UNION ALL instead of OR conditions when appropriate
- Consider using temp table approach if multiple subqueries exist
- Optimize index-friendly column selection
- Keep aggregations at the outermost level when possible

Legacy SQL:
{legacy_sql}

Return ONLY the optimized SQL. No explanations.
"""
        )

        # Ranking prompt
        self.rank_prompt = ChatPromptTemplate.from_template(
            """
You are ranking three different SQL optimization approaches derived from the same legacy SQL.
Score each candidate on:
- Correctness (0-10): Does it return the same results as the legacy query?
- Performance (0-10): Which approach would execute fastest?

Legacy SQL:
{legacy_sql}

Candidate 1 (CTE-based):
{c1}

Candidate 2 (Window Functions + JOINs):
{c2}

Candidate 3 (Subquery Elimination):
{c3}

Respond in this EXACT JSON format:
{{
  "scores": {{
    "correctness": [score1, score2, score3],
    "performance": [score1, score2, score3]
  }},
  "totals": [total1, total2, total3],
  "best_index": 1,
  "explanation": "Why this approach is best (2-3 sentences)"
}}
"""
        )

        # ✅ Three separate LLM instances for different strategies
        self.gen_llm1 = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
            huggingfacehub_api_token=hf_key,
            temperature=0.7,
            max_new_tokens=1024,
            top_p=0.95,
        )
        self.gen_chat1 = ChatHuggingFace(llm=self.gen_llm1)

        self.gen_llm2 = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
            huggingfacehub_api_token=hf_key,
            temperature=0.5,
            max_new_tokens=1024,
            top_p=0.95,
        )
        self.gen_chat2 = ChatHuggingFace(llm=self.gen_llm2)

        self.gen_llm3 = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
            huggingfacehub_api_token=hf_key,
            temperature=0.6,
            max_new_tokens=1024,
            top_p=0.90,
        )
        self.gen_chat3 = ChatHuggingFace(llm=self.gen_llm3)

        self.rank_llm = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
            huggingfacehub_api_token=hf_key,
            temperature=0.0,
            max_new_tokens=1024,
        )
        self.rank_chat = ChatHuggingFace(llm=self.rank_llm)

    def _extract_sql(self, raw_response: str) -> str:
        """Extract SQL from response, handling markdown code blocks."""
        sql = raw_response.strip()

        if "```" in sql:
            parts = sql.split("```")
            for part in parts:
                part = part.strip()
                if part.startswith("sql"):
                    sql = part[3:].strip()
                    break
                elif part and any(kw in part.upper() for kw in ["SELECT", "WITH", "INSERT"]):
                    sql = part.strip()
                    break

        sql = sql.strip().strip("`").strip()
        return sql

    def generate_candidates(self, legacy_sql: str, n: int = 3) -> List[str]:
        """Generate 3 DIFFERENT optimization strategies."""
        candidates = []

        print("🔄 Generating Candidate 1 (CTE-based optimization)...")
        try:
            msgs1 = self.strategy1_prompt.format_messages(legacy_sql=legacy_sql)
            out1 = self.gen_chat1.invoke(msgs1)
            sql1 = self._extract_sql(out1.content or "")
            candidates.append(sql1)
            print(f"   ✅ Generated: {sql1[:80]}...")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            candidates.append(legacy_sql)

        print("🔄 Generating Candidate 2 (Window Functions + JOINs)...")
        try:
            msgs2 = self.strategy2_prompt.format_messages(legacy_sql=legacy_sql)
            out2 = self.gen_chat2.invoke(msgs2)
            sql2 = self._extract_sql(out2.content or "")
            candidates.append(sql2)
            print(f"   ✅ Generated: {sql2[:80]}...")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            candidates.append(legacy_sql)

        print("🔄 Generating Candidate 3 (Subquery Elimination)...")
        try:
            msgs3 = self.strategy3_prompt.format_messages(legacy_sql=legacy_sql)
            out3 = self.gen_chat3.invoke(msgs3)
            sql3 = self._extract_sql(out3.content or "")
            candidates.append(sql3)
            print(f"   ✅ Generated: {sql3[:80]}...")
        except Exception as e:
            print(f"   ❌ Error: {e}")
            candidates.append(legacy_sql)

        return candidates

    def rank_candidates(self, legacy_sql: str, candidates: List[str]) -> Tuple[int, Dict, str]:
        """Rank the 3 different candidates."""
        cands = (candidates + [""] * 3)[:3]
        msgs = self.rank_prompt.format_messages(
            legacy_sql=legacy_sql, c1=cands[0], c2=cands[1], c3=cands[2]
        )
        raw = self.rank_chat.invoke(msgs).content.strip()

        def norm3(arr, fill=0):
            if not isinstance(arr, (list, tuple)):
                return [fill, fill, fill]
            arr = list(arr)[:3]
            arr += [fill] * (3 - len(arr))
            return arr

        try:
            if "```" in raw:
                parts = raw.split("```")
                for part in parts:
                    if part.strip().startswith("json"):
                        raw = part[4:].strip()
                        break
                    elif part.strip().startswith("{"):
                        raw = part.strip()
                        break
            data = json.loads(raw)
            best_index = int(data.get("best_index", 1))
            scores = data.get("scores", {})
            corr = norm3(scores.get("correctness", []), 0)
            perf = norm3(scores.get("performance", []), 0)
            scores = {"correctness": corr, "performance": perf}
            totals = norm3(data.get("totals", []), 0)
            explanation = data.get("explanation", "")
            if not isinstance(explanation, str):
                explanation = str(explanation)
        except Exception as e:
            print(f"❌ Ranking parse error: {e}")
            best_index = 1
            scores = {"correctness": [7, 6, 6], "performance": [7, 6, 6]}
            totals = [14, 12, 12]
            explanation = "Unable to parse ranking. Defaulted to Candidate 1."

        if best_index not in (1, 2, 3):
            best_index = 1

        return best_index, {"scores": scores, "totals": totals}, explanation