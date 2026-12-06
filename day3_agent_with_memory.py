"""
Day 3: Memory - Agents That Don't Forget
========================================

Problem: every time you run day2_agent_with_tools.py, the agent starts as a
blank slate. It doesn't know who you are, what it researched yesterday, or
what you prefer.

Two kinds of memory fix this:

1. SHORT-TERM memory = the `messages` list inside ONE run (you already have it).
   Problem: it grows forever and eventually blows the context window.
   Fix: trim old messages (see `trim_messages`).

2. LONG-TERM memory = a file (memory.json) that survives between runs.
   - The agent READS it at startup (injected into the system prompt)
   - The agent WRITES to it with a tool (remember_fact)

Run: python day3_agent_with_memory.py
Try running it several times with different queries and watch it learn.
"""

import requests
import json
import os
from datetime import datetime
from dotenv import load_dotenv
from ddgs import DDGS
import re

load_dotenv()

NOTES_FILE = "notes.txt"
MEMORY_FILE = "memory.json"   # <-- LONG-TERM memory lives here
MAX_MESSAGES = 12             # <-- SHORT-TERM memory limit (see trim_messages)

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_\-]{4,}",           # OpenAI/Anthropic-style keys
    r"fm_[A-Za-z0-9]{8,}",              # your freemodel.in keys
    r"(?i)\b(api[_ ]?key|password|passwd|token|secret|bearer)\b",
    r"[A-Za-z0-9+/=_\-]{32,}",          # any long random-looking string
]

# =============================================================================
# STEP 1: Long-term memory (load / save)
# =============================================================================

def load_memory():
    """Read long-term memory from disk. Returns {} if none exists yet."""
    if not os.path.exists(MEMORY_FILE):
        return {"facts": [], "past_tasks": []}
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        # Corrupted memory file should never crash the agent
        return {"facts": [], "past_tasks": []}


def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, indent=2, ensure_ascii=False)


def format_memory_for_prompt(memory):
    """Turn the memory dict into text the LLM can read in its system prompt."""
    if not memory["facts"] and not memory["past_tasks"]:
        return "You have no memories yet. This is your first session with this user."

    text = ""
    if memory["facts"]:
        text += "Things you know about the user (long-term memory):\n"
        for fact in memory["facts"]:
            text += f"- {fact}\n"
    if memory["past_tasks"]:
        text += "\nYour most recent past tasks:\n"
        for task in memory["past_tasks"][-5:]:   # only last 5, keep prompt small
            text += f"- [{task['date']}] {task['query']} -> {task['summary']}\n"
    return text

def looks_like_secret(text):
    return any(re.search(p, text) for p in SECRET_PATTERNS)

# =============================================================================
# STEP 2: Tools (Day 2 tools + remember_fact)
# =============================================================================

def get_current_date():
    return datetime.now().strftime("%Y-%m-%d")


def search_web(query, max_results=5):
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
    safe_path = os.path.basename(path)
    if not os.path.exists(safe_path):
        return f"File not found: {safe_path}"
    try:
        with open(safe_path, "r", encoding="utf-8") as f:
            return f.read()[:5000]
    except Exception as e:
        return f"Read error: {e}"


def save_note(content):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        with open(NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n--- Note saved at {timestamp} ---\n{content}\n")
        return f"Successfully saved to {NOTES_FILE}"
    except Exception as e:
        return f"Save error: {e}"


def remember_fact(fact):
    """NEW: Store a durable fact about the user in long-term memory."""
    memory = load_memory()
    fact = str(fact).strip()[:300]          # cap length - never trust LLM output blindly
    if not fact:
        return "Nothing to remember."
    if looks_like_secret(fact):
        return "Refused: this looks like a secret or credential. Do not store it." 
    if fact in memory["facts"]:
        return "Already known."
    if len(memory["facts"]) >= 50:          # cap total size so the prompt can't explode
        memory["facts"].pop(0)
    memory["facts"].append(fact)
    save_memory(memory)
    return f"Remembered: {fact}"


TOOLS = {
    "get_current_date": get_current_date,
    "search_web": search_web,
    "read_file": read_file,
    "save_note": save_note,
    "remember_fact": remember_fact,
}

TOOL_DESCRIPTIONS = [
    {
        "name": "get_current_date",
        "description": "Returns today's date in YYYY-MM-DD format.",
        "parameters": {}
    },
    {
        "name": "search_web",
        "description": "Search the internet via DuckDuckGo. Returns titles, URLs and snippets. Use for current events, recent information, or anything you don't know.",
        "parameters": {"query": "The search query string"}
    },
    {
        "name": "read_file",
        "description": "Read a local file in the current directory, e.g. notes.txt.",
        "parameters": {"path": "File name, e.g. 'notes.txt'"}
    },
    {
        "name": "save_note",
        "description": "Save research findings or summaries to notes.txt (appended, with timestamp).",
        "parameters": {"content": "The text content to save"}
    },
    {
        "name": "remember_fact",
        "description": "Store a DURABLE fact about the user in long-term memory so you remember it in future sessions. Use for stable things: their background, goals, preferences, location, tech stack. Do NOT use for research results (use save_note) or temporary things.",
        "parameters": {"fact": "One short, self-contained sentence, e.g. 'User is a Java/Python developer based in Germany'"}
    },
]

# =============================================================================
# STEP 3: LLM call - memory is injected into the system prompt
# =============================================================================

def build_system_prompt(memory):
    prompt = """You are a personal research assistant with access to tools. You MUST use the
provided tools - never answer from your own knowledge.

=== YOUR MEMORY ===
""" + format_memory_for_prompt(memory) + """
=== END MEMORY ===

Rules you always follow:
1. Use your memory to personalize answers. If the user's background or past
   tasks are relevant, tailor the research to them. Don't repeat research
   you already did unless the user asks for an update.
2. For any research question, search the web (at least twice with
   different query phrasings before concluding).
3. ALWAYS save a summary of research findings using save_note before finishing.
4. If the user reveals a durable fact about themselves (background, goals,
   preferences, location), call remember_fact to store it. Never store
   research results or one-off details as facts.
5. Never store secrets or credentials in memory. If the user gives you an API key, password, or token, refuse to store it and warn them.
6. Only after the above may you respond with FINISH.

Available tools:
"""
    for tool in TOOL_DESCRIPTIONS:
        prompt += f"\n- {tool['name']}: {tool['description']}"
        if tool["parameters"]:
            prompt += f"\n  Parameters: {tool['parameters']}"

    prompt += """

To use a tool, respond ONLY with a JSON object in this EXACT format:
{"action": "tool_name", "input": {"param1": "value1"}}

When you have completed the task, respond ONLY with:
{"action": "FINISH", "response": "your final answer here"}

CRITICAL: Your response must be ONLY the JSON object, nothing else.
"""
    return prompt


def call_llm(messages, system_prompt, api_key, model="claude-haiku-5.5"):
    full_messages = [{"role": "system", "content": system_prompt}] + messages

    response = requests.post(
        "https://freemodel.in/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={"model": model, "messages": full_messages, "temperature": 0.1}
    )
    if response.status_code != 200:
        raise Exception(f"API Error: {response.status_code} - {response.text}")
    return response.json()["choices"][0]["message"]["content"]

# =============================================================================
# STEP 4: Short-term memory management
# =============================================================================

def trim_messages(messages, max_messages=MAX_MESSAGES):
    """
    SHORT-TERM memory control. Keep the first message (the original task)
    plus the most recent messages. Drop the middle.

    Why keep the first? The agent must never forget what it was asked to do.
    Why drop the middle? Old tool results (like long search output) are the
    biggest token hogs and the least useful.
    """
    if len(messages) <= max_messages:
        return messages
    trimmed = [messages[0]] + messages[-(max_messages - 1):]
    print(f"   (short-term memory trimmed: {len(messages)} -> {len(trimmed)} messages)")
    return trimmed

# =============================================================================
# STEP 5: The agent loop
# =============================================================================

def run_agent(user_query, api_key, max_iterations=10):
    memory = load_memory()                       # <-- READ long-term memory
    system_prompt = build_system_prompt(memory)  # <-- inject into prompt

    print(f"\n{'='*60}")
    print("Agent starting...")
    print(f"Task: {user_query}")
    print(f"Long-term memory: {len(memory['facts'])} facts, {len(memory['past_tasks'])} past tasks")
    print(f"{'='*60}\n")

    messages = [{"role": "user", "content": user_query}]
    final_response = None

    for iteration in range(max_iterations):
        print(f"Iteration {iteration + 1}")
        print("-" * 60)

        messages = trim_messages(messages)       # <-- control short-term memory
        llm_response = call_llm(messages, system_prompt, api_key)
        print(f"LLM thinks: {llm_response[:300]}")

        try:
            decision = json.loads(llm_response)
        except json.JSONDecodeError:
            cleaned = llm_response.strip().strip('`').replace('json\n', '', 1)
            try:
                decision = json.loads(cleaned)
            except json.JSONDecodeError:
                print("LLM returned invalid JSON.")
                messages.append({"role": "assistant", "content": llm_response})
                messages.append({"role": "user", "content": "Your response was not valid JSON. Respond ONLY with the JSON object as instructed."})
                continue

        if decision.get("action") == "FINISH":
            final_response = decision.get("response")
            print(f"\nDONE! Final answer:\n{final_response}\n")
            break

        tool_name = decision.get("action")
        tool_input = decision.get("input", {})

        if tool_name not in TOOLS:
            print(f"Unknown tool: {tool_name}")
            messages.append({"role": "assistant", "content": llm_response})
            messages.append({"role": "user", "content": f"Tool '{tool_name}' does not exist. Available tools: {list(TOOLS.keys())}"})
            continue

        print(f"Calling tool: {tool_name}({json.dumps(tool_input)[:150]})")

        try:
            result = TOOLS[tool_name](**tool_input) if tool_input else TOOLS[tool_name]()
            result_str = str(result)
            print(f"Tool result: {result_str[:300]}")
            messages.append({"role": "assistant", "content": llm_response})
            messages.append({"role": "user", "content": f"Tool {tool_name} returned: {result_str[:4000]}"})
        except Exception as e:
            print(f"Tool error: {e}")
            messages.append({"role": "assistant", "content": llm_response})
            messages.append({"role": "user", "content": f"Tool {tool_name} crashed with error: {e}. Try a different approach."})

        print()

    # ---- Save this run to long-term memory (episodic memory) ----
    if final_response:
        memory = load_memory()  # reload: remember_fact may have changed it mid-run
        memory["past_tasks"].append({
            "date": datetime.now().strftime("%Y-%m-%d"),
            "query": user_query[:150],
            "summary": str(final_response)[:200].replace("\n", " ")
        })
        memory["past_tasks"] = memory["past_tasks"][-20:]   # keep last 20 only
        save_memory(memory)
        print(f"Run saved to long-term memory ({MEMORY_FILE}).")
    else:
        print("Max iterations reached without finishing.")

    return final_response

# =============================================================================
# STEP 6: Run it - then run it AGAIN
# =============================================================================

if __name__ == "__main__":
    API_KEY = os.getenv("FREEMODEL_API_KEY")
    if not API_KEY:
        raise ValueError("FREEMODEL_API_KEY not found. Create a .env file with: FREEMODEL_API_KEY=your_key_here")

    # RUN 1: tell it about yourself. It should call remember_fact.
    # RUN 2 (change the query below): ask something that depends on that fact,
    #        WITHOUT repeating who you are. Watch it use its memory.
    run_agent(
        user_query=(
           
           "I also do Housekeeping  and  cleaning works till I get a good job in IT field."
           "what do you think about it? Can you give me some tips to get a good job in IT field?"
           ),
        api_key=API_KEY
    )
