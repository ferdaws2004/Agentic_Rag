from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

# 1. Load GOOGLE_API_KEY from the .env file
load_dotenv()

# 2. Create the model (it finds the key by itself)
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

# 3. Send a question
response = llm.invoke("How many UNESCO World Heritage sites does Tunisia have?")

# 4. Print the answer and the token counts
print(response.text)
print(response.usage_metadata)