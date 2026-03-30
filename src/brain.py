import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from configs.config import *

load_dotenv()

# `langchain_google_genai` reads `GOOGLE_API_KEY` from env.
# This project uses `GEMINI_KEY` in `.env`; we map it here.
google_api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_KEY") or GEMINI_KEY
if not google_api_key or "PASTE_" in str(google_api_key):
    raise RuntimeError(
        "Missing Google API key. Set `GEMINI_KEY` (recommended) or `GOOGLE_API_KEY` in your .env."
    )
os.environ["GOOGLE_API_KEY"] = google_api_key


llm = ChatGoogleGenerativeAI(
    model="gemini-3.1-flash-lite-preview",
    temperature=0.7,
    max_tokens=None,
    timeout=None,
    max_retries=2,
)



def analysze_project(project, context):
    prompt = f"""
        You are a freelancer bidding expert.

        Project:
        {project['title']}
        {project.get('description','')}

        My CV :
        {context}

        Decide:
        1. Should I bid? (YES/NO)
        2. Score (0-100)
        3. Just precise only print decision and score.

        Return:
        YES/NO|score   
        """

    response = llm.invoke(prompt)

    # If content is a list, extract the text from the first part
    if isinstance(response.content, list):
        # Usually the text is in the first element under the 'text' key
        res = response.content[0].get('text', '').strip()
    else:
        # If it's a standard string, just strip it
        res = response.content.strip()
    # print(res)

    decision, score = res.split("|")


    return decision == "YES", int(score)



def generate_proposal(project, context):

    prompt = f"""
        Write a professional freelancer proposal.

        Project Description:
        {project['title']}

        Relevant experience:
        {context}

        Rules:
        - under 150 words
        - confident
        - mention similar work
        - begins with “Hi”
        - The proposal should clearly include three bullet points labeled: “What I’ll deliver”, “Why choose me”, and “What’s next step” — with the next step being that I’ll complete the initial setups within three days.
        - Do not include any external links
        - It should be proposal, not proposal's placeholder
        - Put my Name as Naseer if needed
        - do not add * on point labels
        - make it like human writen 
        """

    return llm.invoke(prompt).content[0]['text']



