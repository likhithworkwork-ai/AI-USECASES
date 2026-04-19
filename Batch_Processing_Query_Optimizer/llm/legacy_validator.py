"""
Legacy SQL Validator Agent - FIXED VERSION
Properly handles HuggingFace API responses
"""
import json
import re
from typing import Dict, List, Optional
from huggingface_hub import InferenceClient
from tenacity import retry, stop_after_attempt, wait_exponential
from config import HF_API_KEY, VALIDATION_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS, DEBUG_MODE
from prompts import LEGACY_VALIDATION_PROMPT


class LegacyValidator:
    """
    Advanced Legacy SQL Validator Agent with FIXED LLM calling
    """
    
    def __init__(self):
        """Initialize validator agent"""
        self.client = InferenceClient(token=HF_API_KEY)
        self.model = VALIDATION_MODEL
        self.role = "Legacy SQL Validator Agent"
        self.validation_cache = {}
        
        if DEBUG_MODE:
            print(f"\n{'='*70}")
            print(f"🔍 {self.role} Initialization")
            print(f"{'='*70}")
            print(f"Model: {self.model}")
            print(f"Temperature: {LLM_TEMPERATURE}")
            print(f"Max Tokens: {LLM_MAX_TOKENS}")
            print(f"{'='*70}\n")
    
    def _preprocess_query(self, query: str) -> str:
        """Preprocess SQL query for validation"""
        query = re.sub(r'\s+', ' ', query.strip())
        query = re.sub(r'--[^\n]*', '', query)
        query = re.sub(r'/\*.*?\*/', '', query, flags=re.DOTALL)
        return query
    
    def _basic_validation(self, query: str) -> Dict:
        """Perform basic client-side validation"""
        issues = []
        score = 100
        
        if len(query) < 10:
            issues.append("Query too short (less than 10 characters)")
            score -= 30
        
        query_upper = query.upper()
        has_sql_keyword = any(keyword in query_upper for keyword in [
            'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP'
        ])
        
        if not has_sql_keyword:
            issues.append("No SQL command keyword found")
            score -= 40
        
        if '(+)' in query:
            issues.append("Uses deprecated Oracle outer join syntax (+)")
            score -= 15
        
        if 'FROM' in query_upper and ',' in query and 'JOIN' not in query_upper:
            issues.append("Appears to use old comma-based JOIN syntax")
            score -= 10
        
        if re.search(r'SELECT\s+\*', query_upper):
            issues.append("Uses SELECT * instead of explicit columns")
            score -= 5
        
        return {
            'issues': issues,
            'score_adjustment': max(0, score - 100)
        }
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def _call_llm_validator(self, query: str) -> str:
        """
        FIXED: Properly calls LLM for validation
        """
        if DEBUG_MODE:
            print(f"   🤖 Calling LLM validator...")
        
        prompt = LEGACY_VALIDATION_PROMPT.format(legacy_query=query)
        
        messages = [
            {
                "role": "system",
                "content": "You are an expert Oracle Database Administrator with 20+ years of experience in SQL validation, performance tuning, and security auditing."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
        
        # FIXED: Proper API call
        response = self.client.chat_completion(
            messages=messages,
            model=self.model,
            max_tokens=LLM_MAX_TOKENS,
            temperature=LLM_TEMPERATURE
        )
        
        # FIXED: Proper response extraction
        response_text = None
        
        if hasattr(response, 'choices'):
            if len(response.choices) > 0:
                choice = response.choices[0]
                if hasattr(choice, 'message'):
                    response_text = choice.message.content
                elif hasattr(choice, 'text'):
                    response_text = choice.text
        elif isinstance(response, dict):
            if 'choices' in response:
                if len(response['choices']) > 0:
                    choice = response['choices'][0]
                    if 'message' in choice:
                        response_text = choice['message']['content']
                    elif 'text' in choice:
                        response_text = choice['text']
        elif isinstance(response, str):
            response_text = response
        
        if not response_text:
            response_text = str(response)
        
        if DEBUG_MODE:
            print(f"   ✅ LLM response received ({len(response_text)} chars)")
        
        return response_text
    
    def _parse_llm_response(self, response: str, basic_validation: Dict) -> Dict:
        """Parse LLM response and combine with basic validation"""
        try:
            json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response)
            
            if json_match:
                json_str = json_match.group()
                llm_result = json.loads(json_str)
                
                if 'valid' not in llm_result:
                    llm_result['valid'] = 'WARNING'
                if 'score' not in llm_result:
                    llm_result['score'] = 50
                if 'issues' not in llm_result:
                    llm_result['issues'] = []
                
                all_issues = basic_validation['issues'] + llm_result['issues']
                final_score = llm_result['score'] + basic_validation['score_adjustment']
                final_score = max(0, min(100, final_score))
                
                return {
                    'valid': llm_result['valid'],
                    'score': final_score,
                    'issues': all_issues
                }
            
            # Fallback parsing
            valid = 'WARNING'
            if 'PASS' in response.upper():
                valid = 'PASS'
            elif 'FAIL' in response.upper():
                valid = 'FAIL'
            
            score_match = re.search(r'(?:score|rating)[\s:]+(\d+)', response, re.IGNORECASE)
            score = int(score_match.group(1)) if score_match else 50
            score += basic_validation['score_adjustment']
            score = max(0, min(100, score))
            
            return {
                'valid': valid,
                'score': score,
                'issues': basic_validation['issues']
            }
        
        except Exception as e:
            return {
                'valid': 'WARNING',
                'score': 50,
                'issues': basic_validation['issues'] + ['Could not parse validation response']
            }
    
    def validate(self, legacy_query: str) -> Dict:
        """Main validation method"""
        try:
            if DEBUG_MODE:
                print(f"\n{'='*70}")
                print(f"🔍 {self.role}: Starting Validation")
                print(f"{'='*70}")
            
            processed_query = self._preprocess_query(legacy_query)
            basic_result = self._basic_validation(processed_query)
            llm_response = self._call_llm_validator(processed_query)
            final_result = self._parse_llm_response(llm_response, basic_result)
            
            if DEBUG_MODE:
                print(f"\n✅ Validation Complete")
                print(f"Status: {final_result['valid']}")
                print(f"Score: {final_result['score']}/100")
                print(f"{'='*70}\n")
            
            return final_result
        
        except Exception as e:
            print(f"❌ {self.role} Error: {e}")
            return {
                'valid': 'WARNING',
                'score': 50,
                'issues': [f"Validation error: {str(e)[:100]}"]
            }
