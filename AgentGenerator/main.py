from core.orchestrator import run_project

if __name__ == "__main__":
    user_input = input("Enter project request: ")
    final_result = run_project(user_input)
    print("\nFinal Output:\n", final_result)