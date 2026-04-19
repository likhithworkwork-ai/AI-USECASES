"""
Complete LLM Connection Test Suite with Specialized Roles
Tests specific models and API calls to ensure correct setup
"""
import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

load_dotenv()

HF_API_KEY = os.getenv("HF_API_KEY")

print("="*60)
print("🧪 TESTING HUGGINGFACE LLM CONNECTIONS WITH SPECIALIZED MODELS")
print("="*60)

# Test 1: API Key
print("\n1️⃣ Testing API Key...")
if not HF_API_KEY:
    print("❌ HF_API_KEY not found in .env")
    exit(1)
else:
    print(f"✅ API Key found: {HF_API_KEY[:10]}...{HF_API_KEY[-8:]}")

# Create client
print("\n2️⃣ Creating InferenceClient...")
try:
    client = InferenceClient(token=HF_API_KEY)
    print("✅ InferenceClient created successfully")
except Exception as e:
    print(f"❌ Failed to create client: {e}")
    exit(1)

# Specialized models for each task
models = {
    "Optimizer": "Qwen/Qwen2.5-Coder-7B-Instruct",
    "Validator": "Qwen/Qwen2.5-Coder-7B-Instruct",
    "Scorer": "meta-llama/Llama-3.2-3B-Instruct",
    "Chatbot": "Qwen/Qwen2.5-Coder-7B-Instruct"
}

print("\n3️⃣ Testing Each Specialized Model...")
working_models = []
failed_models = []

for name, model in models.items():
    print(f"\n   Testing {name}: {model}")
    try:
        test_prompt = "Say 'Hello' in one word."
        messages = [{"role": "user", "content": test_prompt}]

        response = client.chat_completion(
            messages=messages,
            model=model,
            max_tokens=50,
            temperature=0.7,
        )

        if hasattr(response, 'choices') and len(response.choices) > 0:
            response_text = response.choices[0].message.content
            print(f"   ✅ {name} WORKS! Response: {response_text[:50]}...")
            working_models.append((name, model))
        else:
            print(f"   ⚠️ {name} returned unexpected format")
            failed_models.append((name, model, "Unexpected response format"))

    except Exception as e:
        error_msg = str(e)
        print(f"   ❌ {name} FAILED: {error_msg[:100]}...")
        failed_models.append((name, model, error_msg))

# Summary
print("\n" + "="*60)
print("📊 TEST SUMMARY")
print("="*60)
print(f"\n✅ Working Models ({len(working_models)}):")
for name, model in working_models:
    print(f"   • {name}: {model}")

if failed_models:
    print(f"\n❌ Failed Models ({len(failed_models)}):")
    for name, model, error in failed_models:
        print(f"   • {name}: {model}")
        print(f"     Error: {error[:80]}...")

print("\n" + "="*60)
print("💡 RECOMMENDATIONS")
print("="*60)

if len(working_models) == len(models):
    print("✅ All models working! Your configuration is correct.")
    print("✅ You can proceed with the application.")
elif len(working_models) > 0:
    print(f"⚠️ {len(working_models)}/{len(models)} models working.")
    print(f"💡 Consider using working models for all tasks:")
    for name, model in working_models:
        print(f"   {name.upper()}_MODEL={model}")
else:
    print("❌ No models working. Possible issues:")
    print("   1. API key may be invalid or expired")
    print("   2. Models may require acceptance of terms on HuggingFace")
    print("   3. Network/firewall blocking HuggingFace API")
    print("\n💡 Action items:")
    print("   1. Visit https://huggingface.co/settings/tokens")
    print("   2. Generate new token with 'Read' access")
    print("   3. Check model pages and accept any required agreements")

print("\n" + "="*60)
