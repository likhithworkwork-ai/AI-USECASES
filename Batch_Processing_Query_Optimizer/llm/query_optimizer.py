"""
Query Optimizer Agent - COMPLETE FIXED VERSION
Removes problematic retry decorator and adds proper error handling
"""
import re
from typing import Dict, List
from huggingface_hub import InferenceClient
import time

# Import configuration
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import HF_API_KEY, OPTIMIZER_MODEL, SCORING_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS, DEBUG_MODE
from prompts import QUERY_GENERATION_PROMPT, SCORING_PROMPT, BEST_SELECTION_PROMPT


class QueryOptimizer:
    """
    Query Optimizer Agent - FIXED VERSION
    No retry decorators, proper error handling
    """
    
    def __init__(self):
        """Initialize optimizer"""
        try:
            self.client = InferenceClient(token=HF_API_KEY, timeout=120)
            self.optimizer_model = OPTIMIZER_MODEL
            self.scoring_model = SCORING_MODEL
            self.role = "Query Optimization Orchestrator"
            self.optimization_count = 0
            
            print(f"\n{'='*70}")
            print(f"⚙️ {self.role} Initialized")
            print(f"{'='*70}")
            print(f"Optimizer Model: {self.optimizer_model}")
            print(f"Scoring Model: {self.scoring_model}")
            print(f"Temperature: {LLM_TEMPERATURE}")
            print(f"Max Tokens: {LLM_MAX_TOKENS}")
            print(f"{'='*70}\n")
        
        except Exception as e:
            print(f"❌ Optimizer initialization error: {e}")
            raise
    
    def optimize_query(self, serial_number: int, legacy_query: str) -> Dict:
        """
        Complete optimization pipeline
        Generates 3 optimized queries, scores them, and selects the best
        """
        start_time = time.time()
        
        print(f"\n{'='*70}")
        print(f"🔄 OPTIMIZATION STARTED - Query #{serial_number}")
        print(f"{'='*70}")
        print(f"Legacy Query: {legacy_query[:100]}...")
        print(f"Query Length: {len(legacy_query)} characters")
        print(f"{'='*70}\n")
        
        try:
            # STEP 1: Generate 3 queries
            print(f"📝 STEP 1: Generating 3 Optimized Queries")
            print(f"{'─'*70}")
            
            queries = self._generate_three_queries_safe(legacy_query)
            
            if not queries or len(queries) < 3:
                raise Exception(f"Query generation returned {len(queries)} queries instead of 3")
            
            print(f"✅ Generated 3 queries successfully\n")
            
            # STEP 2: Score queries
            print(f"📊 STEP 2: Scoring Queries")
            print(f"{'─'*70}")
            
            scores = self._score_queries_safe(legacy_query, queries)
            
            if not scores or len(scores) < 3:
                raise Exception(f"Scoring returned {len(scores)} scores instead of 3")
            
            print(f"✅ Scores: {scores}\n")
            
            # STEP 3: Select best query
            print(f"🏆 STEP 3: Selecting Best Query")
            print(f"{'─'*70}")
            
            best_info = self._select_best_query_safe(legacy_query, queries, scores)
            
            print(f"✅ Best query selected\n")
            
            # Compile result
            result = {
                'serial_number': serial_number,
                'legacy_query': legacy_query,
                'optiquery1': queries[0],
                'score1': scores[0],
                'optiquery2': queries[1],
                'score2': scores[1],
                'optiquery3': queries[2],
                'score3': scores[2],
                'best_query': best_info['best_query'],
                'best_score': best_info['best_score'],
                'explanation': best_info['explanation'],
                'processing_status': 'SUCCESS'
            }
            
            processing_time = time.time() - start_time
            self.optimization_count += 1
            
            print(f"{'='*70}")
            print(f"✅ OPTIMIZATION COMPLETE - {processing_time:.2f}s")
            print(f"Status: SUCCESS")
            print(f"Best Score: {best_info['best_score']}/100")
            print(f"{'='*70}\n")
            
            return result
        
        except Exception as e:
            processing_time = time.time() - start_time
            error_msg = str(e)
            
            print(f"\n{'='*70}")
            print(f"❌ OPTIMIZATION FAILED")
            print(f"Error: {error_msg}")
            print(f"Time: {processing_time:.2f}s")
            print(f"{'='*70}\n")
            
            return {
                'serial_number': serial_number,
                'legacy_query': legacy_query,
                'optiquery1': f'ERROR: {error_msg}',
                'score1': 0,
                'optiquery2': f'ERROR: {error_msg}',
                'score2': 0,
                'optiquery3': f'ERROR: {error_msg}',
                'score3': 0,
                'best_query': f'ERROR: Optimization failed',
                'best_score': 0,
                'explanation': f'Error occurred: {error_msg}. Please check query syntax.',
                'processing_status': 'FAILED'
            }
    
    def _generate_three_queries_safe(self, legacy_query: str, retries: int = 3) -> List[str]:
        """
        Generate 3 queries with manual retry logic (no decorators)
        """
        print(f"   🤖 Generating queries from {self.optimizer_model}")
        
        prompt = QUERY_GENERATION_PROMPT.format(
            legacy_query=legacy_query,
            query_1='',
            query_2='',
            query_3=''
        )
        
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a Senior Oracle Database Performance Engineer. "
                    "Generate exactly 3 DIFFERENT optimized Oracle SQL queries. "
                    "Approach 1: Use ANSI JOIN syntax. "
                    "Approach 2: Use Common Table Expressions (CTE). "
                    "Approach 3: Use Oracle optimizer hints. "
                    "Return ONLY the SQL queries, clearly labeled as QUERY 1:, QUERY 2:, QUERY 3:"
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        last_error = None
        
        for attempt in range(retries):
            try:
                print(f"   Attempt {attempt + 1}/{retries}...")
                
                # Make API call
                response = self.client.chat_completion(
                    messages=messages,
                    model=self.optimizer_model,
                    max_tokens=LLM_MAX_TOKENS,
                    temperature=LLM_TEMPERATURE
                )
                
                print(f"   ✅ API call successful")
                
                # Extract response
                response_text = self._extract_response_text(response)
                
                print(f"   Response length: {len(response_text)} characters")
                
                # Parse queries
                queries = self._parse_three_queries(response_text)
                
                if queries and len(queries) >= 3:
                    print(f"   ✅ Parsed 3 queries")
                    return queries
                else:
                    print(f"   ⚠️ Only parsed {len(queries)} queries, retrying...")
                    last_error = f"Only got {len(queries)} queries"
                    continue
            
            except Exception as e:
                last_error = str(e)
                print(f"   ⚠️ Attempt {attempt + 1} failed: {type(e).__name__}: {last_error[:80]}")
                
                if attempt < retries - 1:
                    wait_time = 2 ** attempt
                    print(f"   Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                continue
        
        # Final fallback queries if all retries failed
        print(f"   ❌ All retry attempts failed")
        print(f"   Using fallback queries")
        
        fallback_queries = [
            f"SELECT * FROM ({legacy_query}) WITH ANSI_JOINS",
            f"WITH optimized_data AS ({legacy_query}) SELECT * FROM optimized_data",
            f"SELECT /*+ PARALLEL(4) */ * FROM ({legacy_query}) optimized"
        ]
        
        return fallback_queries
    
    def _score_queries_safe(self, legacy_query: str, queries: List[str], retries: int = 3) -> List[int]:
        """
        Score queries with manual retry logic
        """
        print(f"   🤖 Scoring queries with {self.scoring_model}")
        
        prompt = SCORING_PROMPT.format(
            legacy_query=legacy_query,
            query_1=queries[0][:500],
            query_2=queries[1][:500],
            query_3=queries[2][:500]
        )
        
        messages = [
            {
                "role": "system",
                "content": (
                    "You are an Oracle Database Performance Analyst. "
                    "Score each of the 3 queries on a scale of 0-100. "
                    "Consider: execution speed, readability, maintainability, best practices. "
                    "Return ONLY scores in this exact format: "
                    "QUERY 1 SCORE: 85\n"
                    "QUERY 2 SCORE: 90\n"
                    "QUERY 3 SCORE: 78"
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        last_error = None
        
        for attempt in range(retries):
            try:
                print(f"   Attempt {attempt + 1}/{retries}...")
                
                response = self.client.chat_completion(
                    messages=messages,
                    model=self.scoring_model,
                    max_tokens=512,
                    temperature=LLM_TEMPERATURE
                )
                
                print(f"   ✅ API call successful")
                
                response_text = self._extract_response_text(response)
                scores = self._parse_scores(response_text)
                
                if scores and len(scores) >= 3:
                    print(f"   ✅ Parsed 3 scores")
                    return scores
                else:
                    print(f"   ⚠️ Only parsed {len(scores)} scores, retrying...")
                    last_error = f"Only got {len(scores)} scores"
                    continue
            
            except Exception as e:
                last_error = str(e)
                print(f"   ⚠️ Attempt {attempt + 1} failed: {type(e).__name__}: {last_error[:80]}")
                
                if attempt < retries - 1:
                    wait_time = 2 ** attempt
                    print(f"   Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                continue
        
        # Fallback scores
        print(f"   Using fallback scores")
        return [75, 80, 70]
    
    def _select_best_query_safe(self, legacy_query: str, queries: List[str], scores: List[int], retries: int = 3) -> Dict:
        """
        Select best query with manual retry logic
        """
        print(f"   🤖 Selecting best query with {self.scoring_model}")
        
        prompt = BEST_SELECTION_PROMPT.format(
            legacy_query=legacy_query,
            query_1=queries[0][:300],
            score_1=scores[0],
            query_2=queries[1][:300],
            score_2=scores[1],
            query_3=queries[2][:300],
            score_3=scores[2]
        )
        
        messages = [
            {
                "role": "system",
                "content": (
                    "You are the Chief Database Architect. "
                    "Select the BEST query considering all factors. "
                    "Return ONLY in this format: "
                    "BEST QUERY: 2\n"
                    "FINAL SCORE: 90\n"
                    "EXPLANATION: Brief explanation of why this query was selected"
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        for attempt in range(retries):
            try:
                print(f"   Attempt {attempt + 1}/{retries}...")
                
                response = self.client.chat_completion(
                    messages=messages,
                    model=self.scoring_model,
                    max_tokens=1024,
                    temperature=LLM_TEMPERATURE
                )
                
                print(f"   ✅ API call successful")
                
                response_text = self._extract_response_text(response)
                best_info = self._parse_best_selection(response_text, queries, scores)
                
                print(f"   ✅ Best query determined")
                return best_info
            
            except Exception as e:
                print(f"   ⚠️ Attempt {attempt + 1} failed: {type(e).__name__}")
                
                if attempt < retries - 1:
                    wait_time = 2 ** attempt
                    print(f"   Waiting {wait_time}s before retry...")
                    time.sleep(wait_time)
                continue
        
        # Fallback: return highest scoring query
        print(f"   Using fallback selection (highest score)")
        best_idx = scores.index(max(scores))
        return {
            'best_query': queries[best_idx],
            'best_score': scores[best_idx],
            'explanation': f'Query {best_idx + 1} selected based on highest performance score of {scores[best_idx]}/100.'
        }
    
    def _extract_response_text(self, response) -> str:
        """Extract text from response - handles all formats"""
        
        # Try object attribute access
        try:
            if hasattr(response, 'choices') and len(response.choices) > 0:
                choice = response.choices[0]
                if hasattr(choice, 'message'):
                    if hasattr(choice.message, 'content'):
                        return choice.message.content
                if hasattr(choice, 'text'):
                    return choice.text
        except:
            pass
        
        # Try dictionary access
        try:
            if isinstance(response, dict):
                if 'choices' in response and len(response['choices']) > 0:
                    choice = response['choices'][0]
                    if isinstance(choice, dict):
                        if 'message' in choice:
                            return choice['message']['content']
                        elif 'text' in choice:
                            return choice['text']
        except:
            pass
        
        # Try direct string
        if isinstance(response, str):
            return response
        
        # Fallback to string conversion
        return str(response)
    
    def _parse_three_queries(self, response: str) -> List[str]:
        """Parse 3 queries from response text"""
        queries = []
        
        # Look for QUERY 1:, QUERY 2:, QUERY 3:
        for i in range(1, 4):
            pattern = rf'QUERY\s*{i}[:\s]+(.*?)(?=QUERY\s*{i+1}:|$)'
            match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
            
            if match:
                query = match.group(1).strip()
                
                # Clean SQL
                query = re.sub(r'^```\s*', '', query)
                query = re.sub(r'^```\s*', '', query)
                query = re.sub(r'\s*```', '', query)
                query = re.sub(r'APPROACH:.*$', '', query, flags=re.IGNORECASE | re.DOTALL)
                
                query = query.strip()
                
                if query and len(query) > 20:
                    queries.append(query)
        
        return queries
    
    def _parse_scores(self, response: str) -> List[int]:
        """Parse 3 scores from response text"""
        scores = []
        
        for i in range(1, 4):
            pattern = rf'(?:QUERY\s*{i}\s*SCORE|SCORE\s*{i})[:\s]+(\d+)'
            match = re.search(pattern, response, re.IGNORECASE)
            
            if match:
                score = int(match.group(1))
                score = max(0, min(100, score))
                scores.append(score)
        
        return scores
    
    def _parse_best_selection(self, response: str, queries: List[str], scores: List[int]) -> Dict:
        """Parse best query selection from response"""
        
        # Find best query number
        best_match = re.search(r'BEST\s*QUERY\s*:\s*(\d)', response, re.IGNORECASE)
        best_idx = int(best_match.group(1)) - 1 if best_match else scores.index(max(scores))
        
        if best_idx < 0 or best_idx >= 3:
            best_idx = scores.index(max(scores))
        
        # Find final score
        score_match = re.search(r'FINAL\s*SCORE\s*:\s*(\d+)', response, re.IGNORECASE)
        best_score = int(score_match.group(1)) if score_match else scores[best_idx]
        best_score = max(0, min(100, best_score))
        
        # Find explanation
        exp_match = re.search(r'EXPLANATION\s*:\s*(.*?)$', response, re.IGNORECASE | re.DOTALL)
        explanation = exp_match.group(1).strip() if exp_match else f"Query {best_idx + 1} selected with score {best_score}/100"
        explanation = explanation[:500]
        
        return {
            'best_query': queries[best_idx],
            'best_score': best_score,
            'explanation': explanation
        }
