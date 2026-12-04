"""
Day 1: Your First AI Agent - The Core Loop
============================================

This is a minimal agent that shows you EXACTLY how agents work under the hood.
No frameworks, no magic - just Python + an LLM API.

The agent loop:
1. LLM thinks about the goal and available tools
2. LLM decides what to do next (call a tool OR finish)
3. We execute the tool and add result to history
4. Repeat until done

Run: python day1_simple_agent.py
"""

import requests
import json
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()  # Reads values from .env file into environment variables

# =============================================================================
# STEP 1: Define your tools (functions the agent can call)
# =============================================================================

def get_current_date():
    """Returns today's date in YYYY-MM-DD format."""
    return datetime.now().strftime("%Y-%m-%d")


def calculate_days_between(date1, date2):
    """Calculate days between two dates (YYYY-MM-DD format)."""
    from datetime import datetime
    d1 = datetime.strptime(date1, "%Y-%m-%d")
    d2 = datetime.strptime(date2, "%Y-%m-%d")
    return abs((d2 - d1).days)

def how_many_fridays_between(date1, date2):
    """Calculate how many Fridays are between two dates (YYYY-MM-DD format)."""
    from datetime import datetime, timedelta
    d1 = datetime.strptime(date1, "%Y-%m-%d")
    d2 = datetime.strptime(date2, "%Y-%m-%d")
    
    if d1 > d2:
        d1, d2 = d2, d1  # Swap to ensure d1 is earlier
    
    count = 0
    current_date = d1
    while current_date <= d2:
        if current_date.weekday() == 4:  # Friday is 4
            count += 1
        current_date += timedelta(days=1)
    
    return count


# Map tool names to actual functions
TOOLS = {
    "get_current_date": get_current_date,
    "calculate_days_between": calculate_days_between,
    "how_many_fridays_between": how_many_fridays_between
}

# =============================================================================
# STEP 2: Define tool descriptions (so the LLM knows what tools exist)
# =============================================================================

TOOL_DESCRIPTIONS = [
    {
        "name": "get_current_date",
        "description": "Returns today's date in YYYY-MM-DD format. Use this when you need to know what today's date is.",
        "parameters": {}
    },
    {
        "name": "calculate_days_between",
        "description": "Calculate the number of days between two dates. Both dates must be in YYYY-MM-DD format.",
        "parameters": {
            "date1": "First date (YYYY-MM-DD)",
            "date2": "Second date (YYYY-MM-DD)"
        }
    },
    {
        "name": "how_many_fridays_between",
        "description": "Calculate how many Fridays are between two dates. Both dates must be in YYYY-MM-DD format.",
        "parameters": {
            "date1": "First date (YYYY-MM-DD)",
            "date2": "Second date (YYYY-MM-DD)"
        }
    }
]

# =============================================================================
# STEP 3: Call the LLM (using your freemodel.in API)
# =============================================================================

def call_llm(messages, api_key, model="claude-haiku-5.5"):
    """
    Call freemodel.in API (OpenAI-compatible format).
    Replace with your actual endpoint if different.
    """

    # Build the system prompt that explains available tools
    system_prompt = """You are a helpful assistant that can use tools to answer questions. You MUST use the provided tools to answer. 
Never answer from your own knowledge. You can only answer from your own knowledge if you require the date of any major festivals or holidays.
Available tools:
"""
    for tool in TOOL_DESCRIPTIONS:
        system_prompt += f"\n- {tool['name']}: {tool['description']}"
        if tool['parameters']:
            system_prompt += f"\n  Parameters: {tool['parameters']}"

    system_prompt += """

To use a tool, respond ONLY with a JSON object in this EXACT format:
{"action": "tool_name", "input": {"param1": "value1", "param2": "value2"}}

When you have the final answer, respond ONLY with:
{"action": "FINISH", "response": "your final answer here"}

CRITICAL: Your response must be ONLY the JSON object, nothing else. No explanation before or after.
"""

    # Add system message
    full_messages = [{"role": "system", "content": system_prompt}] + messages

    # Call the API (adjust URL if your freemodel.in has different endpoint)
    response = requests.post(
        "https://freemodel.in/v1/chat/completions",  # Adjust if needed
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": model,
            "messages": full_messages,
            "temperature": 0.1
        }
    )

    if response.status_code != 200:
        raise Exception(f"API Error: {response.status_code} - {response.text}")

    return response.json()["choices"][0]["message"]["content"]

# =============================================================================
# STEP 4: The Agent Loop (THIS IS THE MAGIC)
# =============================================================================

def run_agent(user_query, api_key, max_iterations=5):
    """
    The core agent loop.

    This is ALL an agent is:
    1. Send conversation history to LLM
    2. LLM decides what to do (call tool or finish)
    3. Execute the tool
    4. Add result to history
    5. Repeat
    """

    print(f"\n{'='*60}")
    print(f"🤖 Agent starting...")
    print(f"📝 Your question: {user_query}")
    print(f"{'='*60}\n")

    # Conversation history starts with the user's question
    messages = [
        {"role": "user", "content": user_query}
    ]

    for iteration in range(max_iterations):
        print(f"🔄 Iteration {iteration + 1}")
        print("-" * 60)

        # Ask the LLM what to do next
        llm_response = call_llm(messages, api_key)
        print(f"🧠 LLM thinks: {llm_response[:200]}...")

        # Parse the LLM's decision
        try:
            decision = json.loads(llm_response)
        except json.JSONDecodeError:
            print(f"❌ LLM returned invalid JSON. Response: {llm_response}")
            break

        # Check if agent is done
        if decision.get("action") == "FINISH":
            print(f"\n✅ DONE! Final answer:\n{decision.get('response')}\n")
            return decision.get("response")

        # Execute the tool
        tool_name = decision.get("action")
        tool_input = decision.get("input", {})

        if tool_name not in TOOLS:
            print(f"❌ Unknown tool: {tool_name}")
            break

        print(f"🛠️  Calling tool: {tool_name}({tool_input})")

        # Actually run the function
        try:
            if tool_input:
                result = TOOLS[tool_name](**tool_input)
            else:
                result = TOOLS[tool_name]()

            print(f"📊 Tool result: {result}")

            # Add tool result to conversation history
            messages.append({
                "role": "assistant",
                "content": llm_response
            })
            messages.append({
                "role": "user",
                "content": f"Tool {tool_name} returned: {result}"
            })

        except Exception as e:
            print(f"❌ Tool error: {e}")
            break

        print()

    print("❌ Max iterations reached without finishing.")
    return None

# =============================================================================
# STEP 5: Run it!
# =============================================================================

if __name__ == "__main__":
    # TODO: Replace with your actual freemodel.in API key
    API_KEY = os.getenv("FREEMODEL_API_KEY")
    if not API_KEY:
        raise ValueError("FREEMODEL_API_KEY not found. Create a .env file with: FREEMODEL_API_KEY=your_key_here")

    # Test question
    result = run_agent(
        user_query="How many Fridays are there until the Ramadan 2027 starts?",
        api_key=API_KEY
    )

    print(f"\n{'='*60}")
    print("🎯 What you just learned:")
    print("- An agent is just a loop where the LLM decides what to do")
    print("- Tools are Python functions the agent can call")
    print("- The LLM never executes anything - it only makes decisions")
    print("- You control what the agent can do by choosing which tools to give it")
    print(f"{'='*60}\n")
