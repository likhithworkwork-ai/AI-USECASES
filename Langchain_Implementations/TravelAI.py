from langchain_ollama import ChatOllama
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

def main():
    print("Creative Idea Generator (Mistral via Ollama)")
    
    prompt_topic = input("Enter a topic or area for idea generation:\n").strip()
    if not prompt_topic:
        print("Please provide a topic!")
        return

    prompt_template = (
        "You are a creative brainstorming AI. Generate ten unique, actionable ideas for: {input}"
    )
    prompt = ChatPromptTemplate.from_template(prompt_template)

    # Use local Mistral model via Ollama
    llm = ChatOllama(model="mistral")
    
    # Create the chain with output parser
    output_parser = StrOutputParser()
    chain = prompt | llm | output_parser

    print("\nGenerating ideas... (this may take a moment)\n")
    result = chain.invoke({"input": prompt_topic})

    print("Generated Ideas:\n")
    print(result)

if __name__ == "__main__":
    main()