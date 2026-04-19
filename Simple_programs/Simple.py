# Use a pipeline as a high-level helper
from transformers import pipeline

qa = pipeline("question-answering", model="deepset/roberta-base-squad2")

context="""
It is Gen AI is a branch of artificial inteligence that enables computers to create new content - such as images, audio,video and even software codes in response to prompt or user request.Rather than simply  recognizing or clasifying data,generative AI learns patterns and structures from vast datasets and then use this knowledage to generate original outputs that may look ,sound,or read as if created by humans.Gen AI works on training on large data ,Foundation models,generating content.Application of generative AI HealthCare,Finance,Entertainment and Media,Education,Marketing and Retail,Software Developement it is acrosss every sector to optimize operations ,fuel creativity, and automate repetitive task.
"""
questions=[
    "What is gen AI? ",
    "What does Gen AI do? ",
    "What are all the application in gen AI ?",
    
]
for q in questions:
    result=qa(question=q,context=context)
    print(f"Q: {q}\nA: {result['answer']}\n")

out_of_context_question ="What is captial of India?"
result= qa(question=out_of_context_question,context=context)
print(f"Out of context : Q {out_of_context_question}\nA:{result['answer']}\n ")
