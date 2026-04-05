from langchain_google_genai import ChatGoogleGenerativeAI
from configs.config import *

from configs.api_keys import * 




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
        3. Just precise only print decision and score. prefer do and done task.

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

    decision = decision.strip().upper()
    return decision, int(score)



def generate_proposal(project, context):

    # prompt = f"""
    #     Write a professional freelancer proposal.

    #     Project Description:
    #     {project['title']}

    #     Relevant experience:
    #     {context}

    #     Rules:
    #     - under 150 words
    #     - confident
    #     - mention similar work
    #     - begins with “Hi”
    #     - The proposal should clearly include three bullet points labeled: “What I’ll deliver”, “Why choose me”, and “What’s next step” — with the next step being that I’ll complete the initial setups within three days.
    #     - Do not include any external links
    #     - It should be proposal, not proposal's placeholder
    #     - Put my Name as Naseer if needed
    #     - do not add * on point labels
    #     - make it like human writen 
    #     NOTE: The proposal should be direct , no sugatcoating. 
    #     """

    prompt = f"""
        Write a high-conversion Freelancer proposal.

        Project:
        {project['title']}

        My experience:
        {context}

        Instructions:
        - Max 120–140 words
        - Start with "Hi"
        - First 2 lines must show clear understanding of the client's problem (not a generic intro)
        - Sound like an expert who has already built something similar
        - Include 1–2 specific technical hints (tools, approach, or architecture)
        - Mention similar work naturally (no vague claims)
        - Keep tone direct, confident, and human (no fluff, no buzzwords)
        - Avoid generic phrases like "I am an experienced developer"
        - Do NOT use structured sections like "What I’ll deliver"
        - End with 1 smart question that encourages a reply
        - No external links
        

        Goal:
        Make the client feel: "this person understands my problem and can solve it immediately"
        """

    return llm.invoke(prompt).content[0]['text']



