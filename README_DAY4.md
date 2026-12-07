# Day 4: LangGraph - The Same Agent, But the Framework Does the Loop

**Time:** ~2 hours | **File:** `day4_langgraph_agent.py`

## What changes

You've hand-built the agent loop for 3 days. Now rebuild the **exact same agent** in LangGraph and see what the framework does for you:

| You wrote in Days 1-3 | LangGraph does it |
|---|---|
| `while iteration < max_iterations:` | `graph.invoke()` runs the loop |
| JSON parsing and retry | Automatic tool calling protocol |
| `if tool_name not in TOOLS:` error handling | Built-in error recovery |
| `messages.append(...)` | State management with `add_messages` reducer |
| Routing: tool vs FINISH | `should_continue()` conditional edge |

**What you still write:** tools, the graph structure (nodes + edges), and the decision logic.

## The mental model

Your Day 1-3 agent was **imperative**: "do this, then do that, then loop."

LangGraph is **declarative**: "here are the nodes, here are the edges, now run it."

```
Day 1-3:                    LangGraph:
while not done:             START
  llm_response = call()       |
  if tool:                    v
    execute()              [agent] -----> should_continue?
  else:                       ^              |
    done = True               |              +--"continue"--> [tools]
                              +--"end"-----> END
```

Both are the same loop. LangGraph just wraps it in a graph structure.

## Key new concepts

### 1. `@tool` decorator
Instead of `TOOLS = {...}`, you write:
```python
@tool
def search_web(query: str) -> str:
    """Search the internet. Use for current events."""
    ...
```
The docstring becomes the tool description the LLM sees. The type hints (`query: str`) define the parameters.

### 2. `AgentState` (short-term memory)
```python
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
```
This is LangGraph's version of your `messages` list. The `add_messages` reducer automatically appends, like `messages.append()`.

### 3. Nodes
```python
workflow.add_node("agent", call_model)      # LLM thinking
workflow.add_node("tools", ToolNode(tools))  # Tool execution (automatic!)
```
A node is a function. `call_model` is your Day 1-3 `call_llm()`. `ToolNode` is a prebuilt node that executes tools — you don't write it.

### 4. Edges
```python
workflow.add_edge("tools", "agent")  # After tools, always go back to agent
```
An edge says "after this node, go to that node."

### 5. Conditional edges (routing)
```python
workflow.add_conditional_edges(
    "agent",
    should_continue,
    {"continue": "tools", "end": END}
)
```
After the `agent` node, call `should_continue()`. It returns `"continue"` or `"end"`, and the graph routes accordingly.

## Install and run

```bash
pip install langgraph langchain-anthropic langchain-community langchain-openai
python day4_langgraph_agent.py
```

Expect: the same behavior as Day 3 (searches, saves, remembers), but you wrote less code and no manual loop.

## Experiments

1. **Compare code size.** Line count of `day3_agent_with_memory.py` vs `day4_langgraph_agent.py`. LangGraph eliminates ~50 lines (the loop, JSON parsing, error append logic).

2. **Break a tool.** In `search_web`, add `raise Exception("API down")` at the top. Run the agent. How does LangGraph handle the error? Compare to your Day 2 manual error recovery.

3. **Visualize the graph.** Add this at the end of `create_agent_graph()`:
   ```python
   from IPython.display import Image, display
   display(Image(workflow.get_graph().draw_mermaid_png()))
   ```
   (Requires `pip install pygraphviz` or just look at the Mermaid text with `print(workflow.get_graph().draw_mermaid())`). This shows the structure you built.

4. **Add a new tool.** Copy the `@tool` pattern for `calculate_days_between` from Day 1. Add it to the `tools` list. Run a date query. LangGraph automatically binds it to the LLM — no TOOLS dict update needed.

5. **Inspect the state.** Print `result["messages"]` after `graph.invoke()`. Compare it to your Day 3 `messages` list. Same structure, different wrapper.

## What LangGraph hides (and why that matters)

- **Tool call format:** your Day 1-3 agent used custom JSON `{"action": "...", "input": {...}}`. LangGraph uses the OpenAI function-calling protocol under the hood. You don't see it, but the LLM does.
- **Retries:** if a tool crashes, LangGraph feeds the error back as a `ToolMessage`. You didn't write that — it's built in.
- **State updates:** `add_messages` is a **reducer**. It merges new messages into the state automatically. In Day 3, you wrote `messages.append(...)` manually.

This is good when it works, but when it doesn't, you need to know what's hidden. That's why you built it by hand first.

## Checkpoint - can you answer these?

1. What is the LangGraph equivalent of your Day 1-3 `messages` list?
2. What does `ToolNode(tools)` replace from your Day 2-3 code?
3. Why does `should_continue()` inspect `last_message.tool_calls` instead of parsing JSON?
4. If you wanted to add memory trimming (Day 3's `trim_messages`), where in the graph would you do it?

## Git

```bash
git add day4_langgraph_agent.py README_DAY4.md
git commit -m "Day 4: Rebuilt agent in LangGraph - same behavior, less plumbing"
git push
```

## Tomorrow (Day 5)

LangGraph's real power isn't replacing a simple loop — it's **multi-node graphs** where agents have planning, execution, and reflection steps. Day 5: ReAct pattern (Reason + Act), where the agent explicitly plans before acting.
