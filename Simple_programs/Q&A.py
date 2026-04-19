from transformers import pipeline
qa_pipeline = pipeline("question-answering", model = 'deepset/roberta-base-squad2')
context = """
GeeksforGeeks is a website that provides a wealth of resources for computer science enthusiasts and professionals.
It offers articles, tutorials, and coding challenges on a variety of topics including algorithms, data structures, machine learning, and web development.
The platform is designed to help users improve their coding skills and prepare for technical interviews.
GeeksforGeeks also features a community where users can ask questions, share knowledge, and participate in discussions.
"""
questions = [
    "What does GeeksforGeeks provide?",
    "What topics does GeeksforGeeks cover?",
    "Is there a community on GeeksforGeeks?",
    "What is the purpose of GeeksforGeeks?"
]

for q in questions:
    result = qa_pipeline(question=q, context=context)
    print(f"Q: {q}\nA: {result['answer']}\n")
    # 3. Out-of-context question
out_of_context_question = "What is the capital of India?"
# Since the question is unrelated to the context, we expect a wrong answer or no answer.
result = qa_pipeline(question=out_of_context_question, context=context)
print(f"Out-of-context Q: {out_of_context_question}\nA: {result['answer']}\n")