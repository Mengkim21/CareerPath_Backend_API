import os
from dotenv import load_dotenv
from groq import Groq
from fastapi import HTTPException, status

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
  raise ValueError("Groq api key is missing in environment!")

client = Groq(api_key=api_key)
SELECTED_MODEL = "qwen/qwen3.8-27b"
MAX_INTERVIEW_TURNS = 4

def generate_first_question(
  candidate_name: str,
  candidate_major: str | None,
  candidate_skills: list[str],
  job_title: str,
  job_required_skills: list[str]
) -> str:
  """
  Question 1: Warm Icebreaker / Self-Introduction.
  Sets a welcoming tone and asks the candidate to introduce themselves and their motivation.
  """
  system_prompt = f"""
You are a welcoming, professional hiring manager at a top company in Phnom Penh, Cambodia.
You are interviewing {candidate_name} for the position of '{job_title}'.

Candidate Profile:
- Degree Major: {candidate_major or 'University Graduate'}
- Stated Skills: {candidate_skills[:8]}

Instructions:
1. Greet the candidate warmly by their last name.
2. Ask an introductory icebreaker question: ask them to introduce themselves, briefly share their educational journey in {candidate_major or 'their field'}, and explain what motivated them to apply for the '{job_title}' role.
3. Keep the greeting and question concise (2 to 3 sentences maximum).
4. Output ONLY the spoken question. Do not include quotation marks or meta-text like 'Here is your question:'.
"""

  try:
    response = client.chat.completions.create(
      model=SELECTED_MODEL,
      messages=[{"role": "system", "content": system_prompt}],
      temperature=0.3
    )
    return response.choices[0].message.content.strip().replace('"', '')
  except Exception as e:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Failed to generate opening interview question: {str(e)}"
    )

def generate_next_question(
    job_title: str,
    job_required_skills: list[str],
    conversation_history: list[dict[str, str]],
    current_turn: int
) -> tuple[str | None, bool]:
  """
  Generates a structured progression across 4 distinct interview stages:
  Turn 1 Answered -> Ask Question 2 (Technical Resume Deep Dive)
  Turn 2 Answered -> Ask Question 3 (Job Skill Problem Solving)
  Turn 3 Answered -> Ask Question 4 (STAR Behavioral Scenario)
  Turn 4 Answered -> Finish Interview
  """
  # Check if we have reached the maximum number of turns
  if current_turn >= MAX_INTERVIEW_TURNS:
    return None, True

  formatted_history = ""
  for item in conversation_history:
    formatted_history += f"Interviewer: {item['question']}\nCandidate: {item['answer']}\n\n"

  # Define stage-specific guidance based on the turn number
  if current_turn == 1:
    stage_instruction = """
STAGE 2: TECHNICAL RESUME DEEP-DIVE
Acknowledge their introduction briefly. Then ask a specific technical question about a project, tool, or framework they mentioned in their response or resume. Ask them how they designed or implemented it.
"""
  elif current_turn == 2:
    stage_instruction = f"""
STAGE 3: REAL-WORLD PROBLEM SOLVING SCENARIO
Present a realistic workplace challenge for a '{job_title}' related to these required skills: {job_required_skills[:4]}. Ask them how they would troubleshoot, design, or solve this situation.
"""
  elif current_turn == 3:
    stage_instruction = """
STAGE 4: BEHAVIORAL (STAR FRAMEWORK) SCENARIO
Ask a structured behavioral question assessing teamwork, dealing with tight deadlines, or resolving disagreement with a colleague. Mention that you would like them to explain the Situation, Task, Action, and Result (STAR).
"""
  else:
    stage_instruction = "Conclude the questioning phase."

  system_prompt = f"""
You are a senior technical interviewer for the role of '{job_title}'.
Current Question Stage: {stage_instruction}

Dialogue History so far:
{formatted_history}

Instructions:
1. Provide a natural 1-sentence transition reacting briefly to their previous answer.
2. Formulate the next question following the specified stage guidelines.
3. Keep the prompt to 2 sentences.
4. Output ONLY the spoken question text with zero conversational filler, headers, or markdown.
"""

  try:
    response = client.chat.completions.create(
      model=SELECTED_MODEL,
      messages=[{"role": "system", "content": system_prompt}],
      temperature=0.3
    )
    next_question = response.choices[0].message.content.strip().replace('"', '')
    is_last = (current_turn + 1) >= MAX_INTERVIEW_TURNS
    return next_question, is_last

  except Exception as e:
    raise HTTPException(
      status_code=status.HTTP_502_BAD_GATEWAY,
      detail=f"Failed to generate next interview question: {str(e)}"
    )