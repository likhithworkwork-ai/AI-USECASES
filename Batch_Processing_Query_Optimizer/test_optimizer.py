"""
Test script - FIXED VERSION
"""
import sys
import os
from pathlib import Path

# Setup path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Load env
from dotenv import load_dotenv
load_dotenv()

print("="*70)
print("🔧 INITIALIZING TEST")
print("="*70)

# Check API key
HF_API_KEY = os.getenv("HF_API_KEY")
if not HF_API_KEY:
    print("❌ HF_API_KEY not found!")
    sys.exit(1)

print(f"✅ HF API Key: {'*' * 20}{HF_API_KEY[-8:]}")

# Import optimizer
print("📦 Importing QueryOptimizer...")
from llm.query_optimizer import QueryOptimizer

print("✅ Import successful\n")

def test_optimization():
    """Test optimization"""
    
    print("="*70)
    print("🧪 TESTING QUERY OPTIMIZATION")
    print("="*70 + "\n")
    
    # Create optimizer
    optimizer = QueryOptimizer()
    
    # Test query
    legacy_query = """
    SELECT e.employee_id, e.first_name, e.last_name, d.department_name
    FROM employees e, departments d
    WHERE e.department_id = d.department_id
    AND e.salary > 50000
    ORDER BY e.salary DESC
    """
    
    print("Testing with legacy query:")
    print(legacy_query)
    print("\n" + "="*70 + "\n")
    
    # Run optimization
    result = optimizer.optimize_query(1, legacy_query)
    
    # Print results
    print("\n" + "="*70)
    print("📊 RESULTS")
    print("="*70 + "\n")
    
    print(f"Status: {result['processing_status']}\n")
    
    if result['processing_status'] == 'SUCCESS':
        print(f"✅ Query 1 (Score: {result['score1']}):")
        print(result['optiquery1'][:200] + "...\n")
        
        print(f"✅ Query 2 (Score: {result['score2']}):")
        print(result['optiquery2'][:200] + "...\n")
        
        print(f"✅ Query 3 (Score: {result['score3']}):")
        print(result['optiquery3'][:200] + "...\n")
        
        print(f"🏆 BEST QUERY (Score: {result['best_score']}):")
        print(result['best_query'][:200] + "...\n")
        
        print(f"💡 Explanation:")
        print(result['explanation'])
        
        print("\n✅ TEST PASSED!")
    else:
        print(f"❌ TEST FAILED!")
        print(f"Error: {result['explanation']}")
    
    print("\n" + "="*70 + "\n")

if __name__ == "__main__":
    try:
        test_optimization()
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
