import re
import json
import time
from typing import List, Tuple, Dict
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace  # ✅ Fixed import
from langchain_core.prompts import ChatPromptTemplate
from dotenv import load_dotenv
import os
import pandas as pd

# Load environment
load_dotenv()
HF_API_KEY = os.getenv("HF_API_KEY")
print("HF API Key loaded:", bool(HF_API_KEY))

class InputAgent:
    def __init__(self):
        self.pattern = re.compile(
            r"^\s*(SELECT|INSERT|UPDATE|DELETE|CREATE|DROP|ALTER|WITH|EXPLAIN)\b",
            re.IGNORECASE,
        )

    def validate_query(self, query: str) -> Tuple[bool, str]:
        if not query or not query.strip():
            return False, "Empty query provided."
        if not self.pattern.match(query.strip()):
            return False, "Not a valid SQL query. Please input a legacy SQL statement."
        return True, "Valid SQL query."

class ValidationAgent:
    def __init__(self, hf_key: str):
        self.validate_prompt = ChatPromptTemplate.from_template(
            """
You are an expert legacy SQL validator and syntax fixer.
Your job is to check if this legacy SQL query has syntax errors, typos, or structural issues.

IMPORTANT RULES:
1. If the SQL has syntax errors, fix ONLY the syntax errors - keep it as legacy SQL format
2. Do NOT modernize the SQL (no CTEs unless already present, no window functions unless already present)
3. Do NOT optimize the query - just fix syntax/typos
4. If the SQL is already valid, respond with exactly: VALID
5. If you fix it, return ONLY the corrected legacy SQL without any explanations

Examples:
- Fix "SELCT * FROM users" to "SELECT * FROM users"
- Fix "SELECT * FORM users" to "SELECT * FROM users"
- Fix missing commas, parentheses, or keywords
- Do NOT change "SELECT * FROM users" to use CTEs or modern syntax

Legacy SQL to validate:
{legacy_sql}
"""
        )

        # ✅ Fixed: Use langchain-huggingface + ChatHuggingFace wrapper
        self.llm = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
            huggingfacehub_api_token=hf_key,  # Fixed param name
            temperature=0.1,
            max_new_tokens=512,
            top_p=0.95,
        )
        self.chat_llm = ChatHuggingFace(llm=self.llm)  # ✅ Chat wrapper for chains
        self.chain = self.validate_prompt | self.chat_llm  # ✅ Now works

    def validate_and_fix(self, legacy_sql: str) -> Tuple[bool, str, str, float]:
        start = time.time()
        result = self.chain.invoke({"legacy_sql": legacy_sql}).content.strip()
        duration = time.time() - start

        if result.upper() == "VALID":
            return True, legacy_sql.strip(), "SQL syntax is valid.", duration
        else:
            cleaned = result
            if "```" in cleaned:
                parts = cleaned.split("```")
                for part in parts:
                    if part.strip() and not part.strip().startswith("sql"):
                        if any(keyword in part.upper() for keyword in ["SELECT", "INSERT", "UPDATE", "DELETE", "CREATE"]):
                            cleaned = part.strip()
                            break
            cleaned = cleaned.strip().strip("`").strip()
            return False, cleaned, "SQL had syntax errors and was automatically corrected.", duration

class AnalysisAgent:
    def __init__(self):
        self.patterns = {
            r"SELECT\s*\*": "⚠️ Avoid SELECT *; project only required columns.",
            r"\bJOIN\b": "🔍 Verify join predicates are selective and indexed.",
            r"\bGROUP\s+BY\b": "📊 Consider pre-aggregation filters and correct HAVING usage.",
            r"\bWHERE\b.*\bLIKE\b\s*'%": "🔎 Wildcard-leading LIKE disables index usage.",
            r"\bIN\s*\(": "📝 Large IN lists may benefit from temp tables or JOINs.",
            r"\bOR\b": "⚡ OR-heavy predicates can inhibit index usage.",
        }

    def analyze_query(self, query: str) -> List[str]:
        findings = []
        for pattern, advice in self.patterns.items():
            if re.search(pattern, query, re.IGNORECASE):
                findings.append(advice)
        if not findings:
            findings.append("✅ No obvious performance red flags detected.")
        return findings

# class OptimizationAgent:
#     def __init__(self, hf_key: str):
#         self.gen_prompt = ChatPromptTemplate.from_template(
#             """
# You are a senior SQL performance engineer.
# Rewrite this legacy SQL into MODERN, OPTIMIZED SQL without changing its meaning or results.

# Use best practices:
# - Replace subqueries with CTEs where appropriate
# - Use window functions instead of self-joins when possible
# - Optimize JOIN order and conditions
# - Use proper indexing hints if needed
# - Replace implicit joins with explicit JOIN syntax

# Mandatory Rules for generation:
# - Ensure that each generation will follow separate ways of generation so that there will be differences in the optimized queries.

# Legacy SQL:
# {legacy_sql}

# Return ONLY the optimized SQL query without explanations.
# """
# )       
#         self.rank_prompt = ChatPromptTemplate.from_template(
#             """
# You are ranking three optimized SQL candidates derived from the same legacy SQL.
# Score each candidate on correctness (0-10) and performance (0-10).

# Legacy SQL:
# {legacy_sql}

# Candidate 1:
# {c1}

# Candidate 2:
# {c2}

# Candidate 3:
# {c3}

# Respond in this EXACT JSON format:
# {{
#   "scores": {{
#     "correctness": [score1, score2, score3],
#     "performance": [score1, score2, score3]
#   }},
#   "totals": [total1, total2, total3],
#   "best_index": 3,
#   "explanation": "Brief explanation of why the best candidate wins (2-3 sentences)"
# }}
# """
#         )

#         # ✅ Fixed LLMs with ChatHuggingFace wrappers
#         self.gen_llm = HuggingFaceEndpoint(
#             repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
#             huggingfacehub_api_token=hf_key,
#             temperature=0.7,
#             max_new_tokens=1024,
#             top_p=0.95,
#         )
#         self.gen_chat = ChatHuggingFace(llm=self.gen_llm)

#         self.rank_llm = HuggingFaceEndpoint(
#             repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
#             huggingfacehub_api_token=hf_key,
#             temperature=0.0,
#             max_new_tokens=1024,
#         )
#         self.rank_chat = ChatHuggingFace(llm=self.rank_llm)

#     def generate_candidates(self, legacy_sql: str, n: int = 3) -> List[str]:
#         candidates = []
#         for _ in range(n):
#             msgs = self.gen_prompt.format_messages(legacy_sql=legacy_sql)
#             out = self.gen_chat.invoke(msgs)  # ✅ Use chat wrapper
#             sql = (out.content or "").strip()

#             if "```" in sql:
#                 parts = sql.split("```")
#                 for part in parts:
#                     if part.strip().startswith("sql"):
#                         sql = part[3:].strip()
#                         break
#                     elif part.strip() and any(kw in part.upper() for kw in ["SELECT", "WITH", "INSERT"]):
#                         sql = part.strip()
#                         break
#             sql = sql.strip().strip("`").strip()
#             candidates.append(sql)
#         return candidates

#     def rank_candidates(self, legacy_sql: str, candidates: List[str]) -> Tuple[int, Dict, str]:
#         cands = (candidates + [""] * 3)[:3]
#         msgs = self.rank_prompt.format_messages(
#             legacy_sql=legacy_sql, c1=cands[0], c2=cands[1], c3=cands[2]
#         )
#         raw = self.rank_chat.invoke(msgs).content.strip()  # ✅ Use chat wrapper

#         def norm3(arr, fill=0):
#             if not isinstance(arr, (list, tuple)):
#                 return [fill, fill, fill]
#             arr = list(arr)[:3]
#             arr += [fill] * (3 - len(arr))
#             return arr

#         try:
#             if "```" in raw:
#                 parts = raw.split("```")
#                 for part in parts:
#                     if part.strip().startswith("json"):
#                         raw = part[4:].strip()
#                         break
#                     elif part.strip().startswith("{"):
#                         raw = part.strip()
#                         break
#             data = json.loads(raw)
#             best_index = int(data.get("best_index", 1))
#             scores = data.get("scores", {})
#             corr = norm3(scores.get("correctness", []), 0)
#             perf = norm3(scores.get("performance", []), 0)
#             scores = {"correctness": corr, "performance": perf}
#             totals = norm3(data.get("totals", []), 0)
#             explanation = data.get("explanation", "")
#             if not isinstance(explanation, str):
#                 explanation = str(explanation)
#         except Exception as e:
#             print(f"Ranking parse error: {e}")
#             best_index = 1
#             scores = {"correctness": [7, 6, 6], "performance": [7, 6, 6]}
#             totals = [14, 12, 12]
#             explanation = "Unable to parse detailed ranking. Defaulted to Candidate 1."

#         if best_index not in (1, 2, 3):
#             best_index = 1
#         return best_index, {"scores": scores, "totals": totals}, explanation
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
            top_p=0.85,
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


class SQLAssistantAgent:
    """Intelligent SQL Assistant that can answer theory questions, explain queries, and fetch from history."""

    def __init__(self, hf_key: str):
        self.assistant_prompt = ChatPromptTemplate.from_template(
            """
You are an expert SQL assistant with deep knowledge of SQL optimization, query design, and database concepts.

INSTRUCTIONS:
1. If the user asks a SQL theory question (JOINs, subqueries, indexes, performance, etc.), provide a clear explanation with examples
2. If the user provides a SQL query to explain, analyze it and explain what it does, potential issues, and optimization tips
3. If the user asks about past queries or optimization history, use the provided database context
4. If the query is NOT related to SQL, databases, or queries, politely decline and redirect to SQL topics
5. Always provide concrete SQL examples when explaining concepts
6. Be conversational but technically accurate

DATABASE CONTEXT (if available):
{db_context}

USER QUESTION:
{question}

RESPONSE:
"""
        )

        self.llm = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-V3.2-Exp",
            huggingface_api_key=hf_key,
            temperature=0.4,
            max_new_tokens=1024,
            top_p=0.95,
        )
        self.chain = self.assistant_prompt | self.llm

    def is_sql_related(self, question: str) -> bool:
        """Check if question is SQL-related."""
        sql_keywords = [
            'sql', 'query', 'select', 'join', 'table', 'database', 'index', 'optimization',
            'subquery', 'cte', 'where', 'group by', 'having', 'aggregate', 'primary key',
            'foreign key', 'constraint', 'view', 'stored procedure', 'function', 'trigger',
            'transaction', 'insert', 'update', 'delete', 'create', 'alter', 'drop'
        ]
        question_lower = question.lower()
        return any(keyword in question_lower for keyword in sql_keywords)

    def get_database_context(self, from_db_module) -> str:
        """Fetch recent query history for context."""
        try:
            history = from_db_module.fetch_all_queries(limit=5)
            if not history:
                return "No previous queries in history."

            context_parts = ["Recent optimization history:"]
            for idx, row in enumerate(history, 1):
                # Unpack according to db table structure
                rid, ts, legacy, analysis, c1, c2, c3, best_idx, best_sql, explain = row
                context_parts.append(
                    f"\n{idx}. Query #{rid} ({ts}):\n"
                    f"   Legacy: {legacy[:100]}...\n"
                    f"   Best optimized: {best_sql[:100] if best_sql else 'N/A'}..."
                )
            return "\n".join(context_parts)
        except Exception as e:
            return f"Could not fetch database context: {str(e)}"

    def answer(self, question: str, db_module=None) -> str:
        """Generate an answer to user's SQL-related question."""
        # Check if SQL-related
        if not self.is_sql_related(question):
            return (
                "I'm sorry, but I can only assist with SQL-related queries and database topics. "
                "Please ask me about:\n"
                "- SQL syntax and concepts (JOINs, subqueries, CTEs, etc.)\n"
                "- Query optimization and performance tuning\n"
                "- Database design and best practices\n"
                "- Explaining or analyzing SQL queries\n"
                "- Your past query optimization history\n\n"
                "How can I help you with SQL today?"
            )

        # Get database context if available
        db_context = "No database context available."
        if db_module:
            db_context = self.get_database_context(db_module)

        # Generate response
        try:
            result = self.chain.invoke({
                "db_context": db_context,
                "question": question
            })
            return result.content.strip()
        except Exception as e:
            return f"I encountered an error while processing your question: {str(e)}\nPlease try rephrasing your question."


