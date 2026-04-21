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
    #     Write a high-conversion Freelancer proposal.

    #     Project:
    #     {project['title']}

    #     My experience:
    #     {context}

    #     Instructions:
    #     - Max 120–140 words
    #     - Start with "Hi"
    #     - First 2 lines must show clear understanding of the client's problem (not a generic intro)
    #     - Sound like an expert who has already built something similar
    #     - Include 1–2 specific technical hints (tools, approach, or architecture)
    #     - Mention similar work naturally (no vague claims), precise to the project.
    #     - Keep tone direct, confident, and human (no fluff, no buzzwords)
    #     - Avoid generic phrases like "I am an experienced developer"
    #     - Do NOT use structured sections like "What I’ll deliver"
    #     - End with 1 smart question that encourages a reply
    #     - No external links
        

    #     Goal:
    #     Make the client feel: "this person understands my problem and can solve it immediately"
    #     """

    prompt = f"""
    Write a highly personalized, high-conversion Freelancer proposal.

    Project:
    {project['title']}

    Client description:
    {project.get('description', '')}

    My experience:
    {context}

    Instructions:
    - 110–130 words max
    - Start with "Hi"
    - First 2 lines: restate the client's problem in your own words with specificity (mirror their terminology)
    - Show you’ve solved a closely similar problem with a concrete example (mention tool, dataset, or pipeline detail)
    - Include 1 precise technical approach (e.g., model choice, pipeline step, optimization trick)
    - Include 1 proof signal (result, metric, or outcome if possible)
    - Avoid generic claims or buzzwords completely
    - Keep tone natural, confident, slightly conversational
    - No bullet points or sections
    - End with 1 sharp, relevant question that moves the project forward
    - Make it feel tailored, not reusable

    Goal:
    Client thinks: "This person already understands my exact problem and can start immediately."
    """

    return llm.invoke(prompt).content[0]['text']



