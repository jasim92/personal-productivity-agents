# Day 1: Understanding the Agent Loop

## What You're Building Today

A 50-line Python agent that answers "How many days until Christmas?" by:
1. Calling a `get_current_date` tool
2. Calling a `calculate_days_between` tool
3. Returning the answer

**No frameworks. Pure Python.** This is so you understand what's really happening.

---

## Setup (5 minutes)

1. **Get your API key ready:**
   - Go to your freemodel.in account
   - Copy your API key
   - Paste it into line 169 of `day1_simple_agent.py` where it says `your_freemodel_api_key_here`

2. **Install requirements:**
   ```bash
   pip install requests
   ```

3. **Run it:**
   ```bash
   python day1_simple_agent.py
   ```

---

## What You'll See

```
🤖 Agent starting...
📝 Your question: How many days until Christmas 2026?
============================================================

🔄 Iteration 1
------------------------------------------------------------
🧠 LLM thinks: {"action": "get_current_date", "input": {}}...
🛠️  Calling tool: get_current_date({})
📊 Tool result: 2026-12-03

🔄 Iteration 2
------------------------------------------------------------
🧠 LLM thinks: {"action": "calculate_days_between", "input": {...}}...
🛠️  Calling tool: calculate_days_between({'date1': '2026-12-03', 'date2': '2026-12-25'})
📊 Tool result: 22

🔄 Iteration 3
------------------------------------------------------------
🧠 LLM thinks: {"action": "FINISH", "response": "There are 22 days until Christmas 2026"}...

✅ DONE! Final answer:
There are 22 days until Christmas 2026
```

---

## The Core Concept (Read This First)

An agent is just this loop:

```python
while not done:
    # 1. LLM looks at the goal + tools + history
    decision = llm.think(conversation_history)
    
    # 2. LLM decides: call a tool OR finish
    if decision == "FINISH":
        done = True
    else:
        # 3. Execute the tool
        result = tools[decision.tool_name](**decision.params)
        
        # 4. Add result to history so LLM sees it next iteration
        conversation_history.append(result)
```

**Key insight:** The LLM never actually *does* anything. It only *decides* what to do. Your Python code does the actual work.

---

## Code Walkthrough (20 minutes)

Open `day1_simple_agent.py` and read through it. Here's what each section does:

### 1. Tools (Lines 18-30)
These are just normal Python functions. Nothing special.

```python
def get_current_date():
    return datetime.now().strftime("%Y-%m-%d")
```

The agent can call this because we:
- Put it in the `TOOLS` dictionary (line 28)
- Described it to the LLM in `TOOL_DESCRIPTIONS` (line 36)

**Try this:** Add a new tool called `get_weather(city)` that returns fake weather data. The agent will automatically be able to use it!

### 2. Tool Descriptions (Lines 36-52)
This is how the LLM knows what tools exist. It's just a list of JSON objects.

**Important:** The LLM can't see your Python code. It only knows what you tell it in the description.

### 3. LLM Call (Lines 58-93)
This sends the conversation history to your freemodel.in API and gets back a decision.

The system prompt (lines 65-82) teaches the LLM:
- What tools are available
- How to format its responses (JSON only)
- When to call a tool vs. when to finish

### 4. The Agent Loop (Lines 99-181)
**This is the heart of the agent.** Read lines 100-120 carefully.

The loop:
1. Sends conversation to LLM (line 136)
2. Parses LLM's decision (line 142)
3. Checks if done (line 148)
4. Executes the tool if not done (lines 158-167)
5. Adds result to conversation (lines 170-177)
6. Repeats

---

## Experiments (30 minutes)

Now that it works, break it and fix it. This is how you learn.

### Experiment 1: Try Different Questions
Change line 185 to ask:
- `"What is today's date?"`
- `"How many days were between January 1st 2026 and today?"`
- `"What is the weather like?"` (This should fail - why?)

### Experiment 2: Add a New Tool
Add this tool:

```python
def add_numbers(a, b):
    """Add two numbers together."""
    return a + b
```

Then:
1. Add it to `TOOLS` dict
2. Add its description to `TOOL_DESCRIPTIONS`
3. Ask: `"What is 234 + 567?"`

Watch the agent use it!

### Experiment 3: Break It On Purpose
- Remove `get_current_date` from `TOOLS` but keep the description → What happens?
- Change line 82 to output XML instead of JSON → How does it fail?
- Set `max_iterations=1` on line 185 → Why does it not finish?

### Experiment 4: See the Raw Conversation
Add this after line 177:

```python
print(f"💬 Full conversation so far:")
print(json.dumps(messages, indent=2))
```

Now you can see exactly what the LLM sees at each step.

---

## Key Takeaways (Write These Down)

1. **An agent = a loop where an LLM makes decisions**
   - Not magic, just `while not done: decide_then_act()`

2. **The LLM never executes code - it only returns JSON telling you what to execute**
   - That's why we have the `TOOLS` dictionary

3. **Tools are superpowers**
   - Without tools, agents are just chatbots
   - With tools, they can search, calculate, read files, send emails, etc.

4. **Conversation history is memory**
   - Each tool result gets added to `messages`
   - Next iteration, the LLM sees all previous results

5. **You control the agent by controlling the system prompt**
   - Change the prompt → change the behavior
   - This is 80% of agent engineering

---

## Common Issues

**"API Error 401":** Your API key is wrong. Check line 169.

**"LLM returned invalid JSON":** Your model might be adding extra text. Try:
- Using a more capable model (Claude > GPT-3.5)
- Making the system prompt more explicit about "ONLY return JSON"

**"Max iterations reached":** Agent is stuck in a loop. Check:
- Is your LLM properly returning `{"action": "FINISH", ...}`?
- Add `print(llm_response)` to see what it's actually returning

**"Unknown tool":** The LLM hallucinated a tool name. This happens when:
- Tool descriptions are unclear
- Model is too weak
- You need to add "Only use the exact tool names listed above" to system prompt

---

## What's Next?

**Tomorrow (Day 2):** You'll add 3 real tools:
- `search_web(query)` — give your agent internet access
- `read_file(path)` — let it read files
- `save_note(content)` — let it write files

Then you'll ask it: *"Research what skills are in demand for AI engineers and save a summary to notes.txt"*

That's when it clicks — you've built something that actually *does* work for you.

---

## Checkpoint

Before you finish Day 1:

✅ Run the agent and see it answer the Christmas question  
✅ Add one new tool and test it  
✅ Read the code and understand the loop  
✅ Write down in your own words: "An agent is..."  

**Push to GitHub:**
```bash
git init
git add day1_simple_agent.py README_DAY1.md
git commit -m "Day 1: Built first agent from scratch - understand the core loop"
```

---

**Time spent:** ~1.5 hours  
**What you can tell a recruiter:** "I built an AI agent from scratch without any framework to understand how the agent loop works at a fundamental level."
