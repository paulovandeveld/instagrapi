import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_KEY")

genai.configure(api_key=GEMINI_API_KEY)

print("Testing Gemini API Key...")

try:
    for model in genai.list_models():
        if 'generateContent' in model.supported_generation_methods:
            print(model.name)
    print("\nGemini API Key is working correctly.")
except Exception as e:
    print(f"An error occurred: {e}")

model = genai.GenerativeModel('gemini-2.5-pro')

# The prompt you want to send
prompt_text = "What is the capital of Brazil?"

print(f"\nSending prompt to Gemini: '{prompt_text}'")

try:
    # Generate content
    response = model.generate_content(prompt_text)

    # Print the response from the AI
    print("\n--- Gemini's Response ---")
    print(response.text)
    print("------------------------\n")
    print("Test successful! You are ready to generate interactions.")

except Exception as e:
    print(f"\nAn error occurred while generating content: {e}")
