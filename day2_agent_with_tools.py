"""
Day 2: Tools Are Superpowers
============================

Extends your Day 1 agent with three REAL tools:
- search_web: internet access via DuckDuckGo (free, no API key)
- read_file: read local files
- save_note: write to a notes file

Final exercise: the agent researches in-demand AI engineer skills
and saves a summary to notes.txt — its first REAL work for you.

Requirement: pip install duckduckgo-search

Run: python day2_agent_with_tools.py
"""

import requests
import json
import os
from datetime import datetime
from dotenv import load_dotenv
from ddgs import DDGS  # DuckDuckGo search - free, no API key needed

load_dotenv()

NOTES_FILE = "notes.txt"  # Where the agent saves its work

# =============================================================================
# STEP 1: Tools
# =============================================================================

def get_current_date():
    """Returns today's date in YYYY-MM-DD format."""
    return datetime.now().strftime("%Y-%m-%d")


def search_web(query, max_results=5):
    """Search the web via DuckDuckGo. Returns list of {title, url, snippet}."""
    try:
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", "")
                })
        return json.dumps(results, indent=2) if results else "No results found."
    except Exception as e:
        return f"Search error: {e}"


def read_file(path):
    """Read a local file. Restricts to current directory for safety."""
    safe_path = os.path.basename(path)  # Security: no path traversal!
    if not os.path.exists(safe_path):
        return f"File not found: {safe_path}"
    try:
        with open(safe_path, "r", encoding="utf-8") as f:
            content = f.read()
        return content[:5000]  # Cap at 5000 chars so we don't blow up the context
    except Exception as e:
        return f"Read error: {e}"


def save_note(content):
    """Save content to notes.txt (appended with timestamp)."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        with open(NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n--- Note saved at {timestamp} ---\n{content}\n")
        return f"Successfully saved to {NOTES_FILE}"
    except Exception as e:
        return f"Save error: {e}"


TOOLS = {
    "get_current_date": get_current_date,
    "search_web": search_web,
    "read_file": read_file,
    "save_note": save_note,
}

# =============================================================================
# STEP 2: Tool descriptions
# =============================================================================

TOOL_DESCRIPTIONS = [
    {
        "name": "get_current_date",
        "description": "Returns today's date in YYYY-MM-DD format. Use when you need today's date.",
        "parameters": {}
    },
    {
        "name": "search_web",
        "description": "Search the internet via DuckDuckGo. Returns titles, URLs and snippets of results. Use this for any question about current events, recent information, or anything you don't know. Provide a focused search query.",
        "parameters": {
            "query": "The search query string, e.g. 'most in-demand AI engineer skills 2026'"
        }
    },
    {
        "name": "read_file",
        "description": "Read the contents of a local file in the current directory, e.g. notes.txt. Use this to check what's already saved before adding new notes.",
        "parameters": {
            "path": "File name, e.g. 'notes.txt'"
        }
    },
    {
        "name": "save_note",
        "description": "Save a note to the notes.txt file (appended, with timestamp). Use this to persist research findings, summaries, or any output the user asked to save. Content should be plain text, well formatted.",
        "parameters": {
            "content": "The text content to save"
        }
    }
]

# =============================================================================
# STEP 3: LLM call (same as Day 1, updated system prompt)
# =============================================================================

def call_llm(messages, api_key, model="claude-haiku-5.5"):

    system_prompt = """You are a research assistant with access to tools. You MUST use the
provided tools — never answer from your own knowledge.

Rules you always follow:
1. For any research question, search the web (at least twice with
   different query phrasings before concluding).
2. ALWAYS save a summary of your findings to notes.txt using the
   save_note tool before finishing. This is mandatory — a research
   task is not complete until findings are saved.
3. Only after saving may you respond with FINISH.

Available tools:
"""
    for tool in TOOL_DESCRIPTIONS:
        system_prompt += f"\n- {tool['name']}: {tool['description']}"
        if tool['parameters']:
            system_prompt += f"\n  Parameters: {tool['parameters']}"

    system_prompt += """

To use a tool, respond ONLY with a JSON object in this EXACT format:
{"action": "tool_name", "input": {"param1": "value1"}}

When you have completed the task and have the final answer, respond ONLY with:
{"action": "FINISH", "response": "your final answer here"}

CRITICAL: Your response must be ONLY the JSON object, nothing else.
"""

    full_messages = [{"role": "system", "content": system_prompt}] + messages

    response = requests.post(
        "https://freemodel.in/v1/chat/completions",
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
# STEP 4: The agent loop (same core loop, more iterations for research)
# =============================================================================

def run_agent(user_query, api_key, max_iterations=10):
    print(f"\n{'='*60}")
    print(f"🤖 Agent starting...")
    print(f"📝 Your task: {user_query}")
    print(f"{'='*60}\n")

    messages = [{"role": "user", "content": user_query}]

    for iteration in range(max_iterations):
        print(f"🔄 Iteration {iteration + 1}")
        print("-" * 60)

        llm_response = call_llm(messages, api_key)
        print(f"🧠 LLM thinks: {llm_response[:300]}")

        try:
            decision = json.loads(llm_response)
        except json.JSONDecodeError:
            # Retry once - LLM sometimes wraps JSON in markdown
            cleaned = llm_response.strip().strip('`').replace('json\n', '', 1)
            try:
                decision = json.loads(cleaned)
            except json.JSONDecodeError:
                print(f"❌ LLM returned invalid JSON.")
                messages.append({"role": "assistant", "content": llm_response})
                messages.append({"role": "user", "content": "Your response was not valid JSON. Respond ONLY with the JSON object as instructed."})
                continue

        if decision.get("action") == "FINISH":
            print(f"\n✅ DONE! Final answer:\n{decision.get('response')}\n")
            return decision.get("response")

        tool_name = decision.get("action")
        tool_input = decision.get("input", {})

        if tool_name not in TOOLS:
            print(f"❌ Unknown tool: {tool_name}")
            messages.append({"role": "assistant", "content": llm_response})
            messages.append({"role": "user", "content": f"Tool '{tool_name}' does not exist. Available tools: {list(TOOLS.keys())}"})
            continue

        print(f"🛠️  Calling tool: {tool_name}({json.dumps(tool_input)[:150]})")

        try:
            if tool_input:
                result = TOOLS[tool_name](**tool_input)
            else:
                result = TOOLS[tool_name]()

            result_str = str(result)
            print(f"📊 Tool result: {result_str[:300]}")

            messages.append({"role": "assistant", "content": llm_response})
            messages.append({
                "role": "user",
                "content": f"Tool {tool_name} returned: {result_str[:4000]}"
            })

        except Exception as e:
            print(f"❌ Tool error: {e}")
            messages.append({"role": "assistant", "content": llm_response})
            messages.append({"role": "user", "content": f"Tool {tool_name} crashed with error: {e}. Try a different approach."})

        print()

    print("❌ Max iterations reached without finishing.")
    return None

# =============================================================================
# STEP 5: Run it — the agent's first real job
# =============================================================================

if __name__ == "__main__":
    API_KEY = os.getenv("FREEMODEL_API_KEY")
    if not API_KEY:
        raise ValueError("FREEMODEL_API_KEY not found. Create a .env file with: FREEMODEL_API_KEY=your_key_here")

    # The agent's first REAL work: research + save
    result = run_agent(
        user_query=(
            "how many days untill Ramadan 2027?"
        ),
        api_key=API_KEY
    )

    print(f"\n{'='*60}")
    print("🎯 What you learned today:")
    print("- Tools give the agent REAL capabilities (internet, files)")
    print("- Error handling in the loop makes agents robust")
    print("- Tool results go into the conversation as context")
    print("- The agent chains tools: search → think → save")
    print(f"{'='*60}")
    print(f"\n📄 Check '{NOTES_FILE}' to see what your agent saved!\n")
