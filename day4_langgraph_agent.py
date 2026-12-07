"""
Day 4: LangGraph - The Same Agent, But the Framework Does the Loop
==================================================================

You've hand-built the agent loop for 3 days. Now rebuild the same agent in
LangGraph and see what the framework does for you:

- The while loop? LangGraph runs it.
- JSON parsing and retry? LangGraph handles it.
- Tool calling? LangGraph routes it automatically.
- Error recovery? Built in.
- Memory? LangGraph has a "state" object.

What you still write: tools, the graph structure, and the decision logic.

Install: pip install langgraph langchain-anthropic langchain-community

Run: python day4_langgraph_agent.py
"""

import os
import json
from datetime import datetime
from typing import TypedDict, Annotated, Sequence
from dotenv import load_dotenv

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langgraph.graph.message import add_messages

# We'll use the OpenAI-compatible endpoint at freemodel.in
from langchain_openai import ChatOpenAI
from networkx import display

load_dotenv()

NOTES_FILE = "notes.txt"
MEMORY_FILE = "memory.json"

# =============================================================================
# STEP 1: Long-term memory (same as Day 3)
# =============================================================================

def load_memory():
    if not os.path.exists(MEMORY_FILE):
        return {"facts": [], "past_tasks": []}
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {"facts": [], "past_tasks": []}


def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, indent=2, ensure_ascii=False)


def format_memory_for_prompt(memory):
    if not memory["facts"] and not memory["past_tasks"]:
        return "You have no memories yet. This is your first session with this user."
    text = ""
    if memory["facts"]:
        text += "Things you know about the user (long-term memory):\n"
        for fact in memory["facts"]:
            text += f"- {fact}\n"
    if memory["past_tasks"]:
        text += "\nYour most recent past tasks:\n"
        for task in memory["past_tasks"][-5:]:
            text += f"- [{task['date']}] {task['query']} -> {task['summary']}\n"
    return text

# =============================================================================
# STEP 2: Tools (LangChain @tool decorator instead of plain functions)
# =============================================================================

@tool
def get_current_date() -> str:
    """Returns today's date in YYYY-MM-DD format."""
    return datetime.now().strftime("%Y-%m-%d")

@tool
def calculate_days_between(date1, date2):
    """Calculate days between two dates (YYYY-MM-DD format)."""
    from datetime import datetime
    d1 = datetime.strptime(date1, "%Y-%m-%d")
    d2 = datetime.strptime(date2, "%Y-%m-%d")
    return abs((d2 - d1).days)

@tool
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

@tool
def search_web(query: str, max_results: int = 5) -> str:
    """Search the internet via DuckDuckGo. Returns titles, URLs and snippets. Use for current events or anything you don't know."""
    try:
        from ddgs import DDGS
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


@tool
def read_file(path: str) -> str:
    """Read a local file in the current directory, e.g. notes.txt."""
    safe_path = os.path.basename(path)
    if not os.path.exists(safe_path):
        return f"File not found: {safe_path}"
    try:
        with open(safe_path, "r", encoding="utf-8") as f:
            return f.read()[:5000]
    except Exception as e:
        return f"Read error: {e}"


@tool
def save_note(content: str) -> str:
    """Save research findings or summaries to notes.txt (appended, with timestamp)."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        with open(NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n--- Note saved at {timestamp} ---\n{content}\n")
        return f"Successfully saved to {NOTES_FILE}"
    except Exception as e:
        return f"Save error: {e}"


@tool
def remember_fact(fact: str) -> str:
    """Store a durable fact about the user in long-term memory. Use for stable things: background, goals, preferences, location. NOT for research results."""
    import re
    SECRET_PATTERNS = [
        r"sk-[A-Za-z0-9_\-]{4,}",
        r"fm_[A-Za-z0-9]{8,}",
        r"(?i)\b(api[_ ]?key|password|passwd|token|secret|bearer)\b",
        r"[A-Za-z0-9+/=_\-]{32,}",
    ]

    def looks_like_secret(text):
        return any(re.search(p, text) for p in SECRET_PATTERNS)

    memory = load_memory()
    fact = str(fact).strip()[:300]
    if not fact:
        return "Nothing to remember."
    if looks_like_secret(fact):
        return "Refused: this looks like a secret or credential. Do not store it."
    if fact in memory["facts"]:
        return "Already known."
    if len(memory["facts"]) >= 50:
        memory["facts"].pop(0)
    memory["facts"].append(fact)
    save_memory(memory)
    return f"Remembered: {fact}"


# List of tools for LangGraph
tools = [get_current_date, search_web, read_file, save_note, remember_fact]

# =============================================================================
# STEP 3: State (LangGraph's short-term memory)
# =============================================================================

class AgentState(TypedDict):
    """
    This is LangGraph's version of the `messages` list.

    The `add_messages` reducer automatically appends new messages,
    exactly like `messages.append()` in your Day 1-3 code.
    """
    messages: Annotated[Sequence[BaseMessage], add_messages]

# =============================================================================
# STEP 4: The LLM node
# =============================================================================

def call_model(state: AgentState):
    """
    This is the 'thinking' step. LangGraph calls this node, which calls the LLM.

    The LLM either:
    - returns a tool call (LangGraph routes to ToolNode automatically)
    - returns a final answer (LangGraph routes to END)

    No JSON parsing, no manual routing. LangGraph does it.
    """
    memory = load_memory()
    system_prompt = f"""You are a personal research assistant with access to tools.

=== YOUR MEMORY ===
{format_memory_for_prompt(memory)}
=== END MEMORY ===

Rules you always follow:
1. Use your memory to personalize answers. Don't repeat research you already did unless asked.
2. For research questions, search the web (at least twice with different phrasings).
3. ALWAYS save a summary of research findings using save_note before finishing.
4. If the user reveals a durable fact (background, goals, preferences), call remember_fact.
5. Only after the above may you finish.

You MUST use the provided tools — never answer from your own knowledge.
"""

    llm = ChatOpenAI(
        model="claude-haiku-5.5",
        base_url="https://freemodel.in/v1",
        api_key=os.getenv("FREEMODEL_API_KEY"),
        temperature=0.1
    )

    # Bind tools to the LLM — this is how LangGraph knows what tools exist
    llm_with_tools = llm.bind_tools(tools)

    # Inject system prompt as the first message if not present
    messages = state["messages"]
    if not messages or not isinstance(messages[0], HumanMessage):
        messages = [HumanMessage(content=system_prompt)] + list(messages)
    else:
        # Prepend system context to first message
        messages = [HumanMessage(content=system_prompt + "\n\n" + messages[0].content)] + list(messages[1:])

    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}

# =============================================================================
# STEP 5: Routing logic (should we continue or stop?)
# =============================================================================

def should_continue(state: AgentState):
    """
    This is the decision point in the graph.

    If the last message has tool_calls, route to the tool node.
    Otherwise, we're done.
    """
    messages = state["messages"]
    last_message = messages[-1]

    # If the LLM called a tool, continue to the tool execution node
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "continue"
    # Otherwise, we're done
    return "end"

# =============================================================================
# STEP 6: Build the graph
# =============================================================================

def create_agent_graph():
    """
    This is the structure of your agent:

    START -> call_model -> should_continue?
                              |
                              +-> "continue" -> tool_node -> call_model (loop)
                              |
                              +-> "end" -> END

    Compare this to your Day 1-3 while loop. It's the same logic, but declarative.
    """
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("agent", call_model)              # The LLM thinking step
    workflow.add_node("tools", ToolNode(tools))         # Tool execution (automatic)

    # Set the entry point
    workflow.set_entry_point("agent")

    # Add conditional edges (the routing logic)
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "continue": "tools",   # If tools were called, go to tool node
            "end": END             # Otherwise, finish
        }
    )

    # After tools run, always go back to the agent
    workflow.add_edge("tools", "agent")
    graph = workflow.compile()
    print(graph.get_graph().draw_mermaid())
    return graph

# =============================================================================
# STEP 7: Run it
# =============================================================================

def run_agent(user_query: str):
    print(f"\n{'='*60}")
    print("🤖 LangGraph Agent starting...")
    print(f"📝 Your task: {user_query}")

    memory = load_memory()
    print(f"💾 Long-term memory: {len(memory['facts'])} facts, {len(memory['past_tasks'])} past tasks")
    print(f"{'='*60}\n")

    graph = create_agent_graph()

    # Run the graph — this replaces your entire while loop from Days 1-3
    result = graph.invoke(
        {"messages": [HumanMessage(content=user_query)]},
        {"recursion_limit": 15}  # max iterations
    )
    
    # print(f"my result is {result["messages"]}")

    # Extract final answer
    final_message = result["messages"][-1]
    final_response = final_message.content

    print(f"\n✅ DONE! Final answer:\n{final_response}\n")

    # Save to episodic memory (same as Day 3)
    memory = load_memory()
    memory["past_tasks"].append({
        "date": datetime.now().strftime("%Y-%m-%d"),
        "query": user_query[:150],
        "summary": str(final_response)[:200].replace("\n", " ")
    })
    memory["past_tasks"] = memory["past_tasks"][-20:]
    save_memory(memory)

    return final_response


if __name__ == "__main__":
    API_KEY = os.getenv("FREEMODEL_API_KEY")
    if not API_KEY:
        raise ValueError("FREEMODEL_API_KEY not found. Create a .env file.")

    # Same test as Day 3
    run_agent(
        "how many fridays are there until the Eid 2027 starts?"
    )
