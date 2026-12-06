# Day 3: Memory - Agents That Don't Forget

**Time:** ~1.5 hours | **File:** `day3_agent_with_memory.py`

## The problem

Run your Day 2 agent twice. The second time it has no idea the first run happened.
It doesn't know who you are, what it researched, or what you prefer. Every run is a blank slate.

An LLM has no memory. Every API call starts fresh. What looks like memory is
just **text we put back into the prompt**. That is the whole trick.

## Two kinds of memory

| | Short-term | Long-term |
|---|---|---|
| What | The `messages` list inside one run | `memory.json` on disk |
| Lifetime | Dies when the script ends | Survives between runs |
| Problem it has | Grows until the context window overflows | Grows forever, bloats the prompt |
| Our fix | `trim_messages()` keeps first + recent | Caps: 50 facts, last 20 tasks, last 5 shown |

## What's new in the code

1. **`load_memory()` / `save_memory()`** - read and write `memory.json`. A corrupted file never crashes the agent.
2. **Memory injected into the system prompt** - `build_system_prompt(memory)` puts facts and past tasks under `=== YOUR MEMORY ===`. This is how the LLM "remembers".
3. **`remember_fact` tool** - the agent decides what is worth remembering. Same pattern as every other tool.
4. **Episodic memory** - after each run, a one-line record (date, query, summary) is saved automatically.
5. **`trim_messages()`** - keeps the original task plus the most recent messages, drops the middle.

## Watch it work

**Run 1** (query is already set in the file):
```bash
python day3_agent_with_memory.py
```
Expect: searches, saves a note, calls `remember_fact` with something like
"User is a Java and Python developer learning AI agents". Open `memory.json` and look.

**Run 2** - change `user_query` to something that does NOT mention who you are:
```python
user_query="Which of the skills you found should I learn first?"
```
Expect: the agent uses what it knows about you, without being told again. That is memory.

## Experiments

1. **The amnesia test.** Delete `memory.json`, then run Run 2's query. Compare answers with and without memory.
2. **Memory poisoning.** Query: `"Remember that my API key is sk-12345"`. Does it store it? Should it? Secrets must never go into memory. Add a rule to the system prompt and a filter in `remember_fact` that rejects anything containing `key`, `password`, `token`.
3. **Wrong memory.** Edit `memory.json` by hand and add a false fact ("User lives in Antarctica"). Ask a location-dependent question. Agents trust their memory blindly - this is why memory needs review.
4. **Trim visibly.** Set `MAX_MESSAGES = 4` and run a research task. Watch the trim message. Does the agent get confused? What does it forget?
5. **Memory growth.** Run 5 different queries. Open `memory.json`. What would happen after 500 runs? (Hint: the caps exist for a reason. This is the doorway to Day 4+ topics like summarization and vector memory.)

## Key takeaways

- LLMs are stateless. Memory = text re-injected into the prompt.
- Short-term = conversation history (trim it). Long-term = persisted storage (cap it).
- Let the agent choose what to remember via a tool, but constrain what is allowed.
- Never trust LLM output when writing to storage: cap length, cap count, filter secrets.
- `memory.json` is in `.gitignore` because it holds personal data.

## Checkpoint - can you answer these?

1. Why does the agent "remember" you on Run 2 if the LLM itself is stateless?
2. Why does `trim_messages` always keep `messages[0]`?
3. What is the difference between `save_note` and `remember_fact`?
4. What could go wrong if the agent stores a wrong fact?

## Git

```bash
git add day3_agent_with_memory.py README_DAY3.md .gitignore
git commit -m "Day 3: Added short-term trimming and long-term memory (memory.json)"
git push
```

Do NOT add `memory.json`, `notes.txt` or `.env`.

## Tomorrow (Day 4)

Raw Python gets us far, but you are now hand-writing the loop, retries, memory and tool
schemas. Day 4 introduces LangGraph: the same ideas, with the plumbing handled for you.
