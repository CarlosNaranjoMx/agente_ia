import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq
from agent import Agent

# Cargar variables de entorno desde .env.local
dotenv_path = Path(__file__).resolve().parent / ".env.local"
load_dotenv(dotenv_path)

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    raise RuntimeError(
        "No se encontró la clave GROQ_API_KEY. Agrega GROQ_API_KEY a .env.local con tu clave de Groq."
    )

model_name = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
temperature = float(os.getenv("GROQ_TEMPERATURE", "1"))
max_completion_tokens = int(os.getenv("GROQ_MAX_COMPLETION_TOKENS", "1024"))
top_p = float(os.getenv("GROQ_TOP_P", "1"))

print("Mi primer agente de IA")
print(f"Usando modelo: {model_name}")
print(f"temperature={temperature}, max_completion_tokens={max_completion_tokens}, top_p={top_p}")

client = Groq(api_key=api_key)
agent = Agent()

while True:
    user_input = input("Tú: ").strip()

    if not user_input:
        continue

    if user_input.lower() in ("salir", "exit", "bye", "sayonara"):
        print("Hasta luego!")
        break

    agent.messages.append({"role": "user", "content": user_input})

    while True:
        response = client.chat.completions.create(
            model=model_name,
            messages=agent.messages,
            functions=agent.functions,
            tool_choice="auto",
            temperature=temperature,
            max_completion_tokens=max_completion_tokens,
            top_p=top_p,
        )

        called_tool = agent.process_response(response)
        if not called_tool:
            break
