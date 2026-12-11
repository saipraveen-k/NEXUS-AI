# How NAIE chooses a model

Routing is ordinary code: it calls no model, and the same inputs give the same choice. There are
three steps, and a later step can't undo an earlier one.

## 1. Read the task

`analyzer.py` scores six things from 0 to 100:

| Part      | Comes from                                                                  |
| --------- | --------------------------------------------------------------------------- |
| Reasoning | The hardest kind of work asked for, how many kinds, and the constraints     |
| Steps     | Kinds of work, sequence words, list items, length                           |
| Domain    | The agent's area (compliance and finance highest), raised by sensitive text |
| Tools     | How many tools, their action level, delegation                              |
| Context   | Size of the prompt, history and tool definitions                            |
| Output    | Long or short answer, JSON, number of items                                 |

Their weighted sum is the complexity score. Hard reasoning over many steps is hard without tools
too, so if the geometric mean of reasoning and steps is above the sum, the score is the average
of the two.

| Score               | Class    | Quality target               |
| ------------------- | -------- | ---------------------------- |
| 34 or less          | Simple   | 40                           |
| More than 34, to 65 | Moderate | 60                           |
| 65 and up           | Complex  | 85, or 94 from a score of 80 |

Organizations can change the thresholds. One demanding word alone doesn't make a task complex.

The analyzer also works out what the task requires (functions, web search, JSON, context size) and
whether it is confidential: sensitive text in the task or the earlier conversation, tools that
read business data, a Supervisor that can delegate, or a finance or compliance agent.

## 2. Remove models that can't or mustn't be used

| Filter          | Removes a model when                                                            |
| --------------- | ------------------------------------------------------------------------------- |
| Connection      | Its provider has no key, or its circuit is open                                 |
| Registry        | It is deprecated                                                                |
| Organization    | Its provider is off, or the model isn't allowed or is excluded                  |
| Capability      | It lacks a required tool type, web access, output format or context size        |
| Privacy         | It runs on a free tier the policy forbids for this task                         |
| Minimum quality | Its rating is under the organization's minimum (adaptive agents)                |
| Budget          | Its maximum cost could pass a limit, or its price is unknown and a limit is set |
| Already tried   | It failed, or was escalated from, in this run                                   |

If none is left, the task stops with `no_eligible_model` or `ai_budget_exceeded` and the reasons.

## 3. Score what is left

| Part        | Score                                                                                 |
| ----------- | ------------------------------------------------------------------------------------- |
| Quality     | 100 at or above the target, minus 6 for each point below. Extra quality earns nothing |
| Reliability | Recorded success rate, starting from 90%                                              |
| Tools       | How completely tool definitions survive the adapter, if tools are needed              |
| Cost        | Cheapest is highest, on a log scale; free is 100                                      |
| Speed       | The rating, or the measured average after 5 calls                                     |

| Preference | Quality | Reliability | Tools | Cost | Speed |
| ---------- | ------- | ----------- | ----- | ---- | ----- |
| Balanced   | 0.35    | 0.25        | 0.15  | 0.15 | 0.10  |
| Quality    | 0.55    | 0.25        | 0.10  | 0.05 | 0.05  |
| Cost       | 0.25    | 0.20        | 0.10  | 0.40 | 0.05  |
| Speed      | 0.25    | 0.20        | 0.10  | 0.10 | 0.35  |

Models more than 8 points under the class target are used only if no other is left. Ties go to
the agent's own model. A fixed agent's only candidate is its own model.

Every decision stores the analysis, each model's scores or reasons for removal, and a sentence
saying why, all shown in **History**.

## Changing it

Quality and speed ratings and prices are in `registry.py`. The ratings are the operator's
judgment, not measurements. To measure:

```bash
cd apps/api
uv run python -m benchmarks.naie                              # offline: choices and estimates
uv run python -m benchmarks.naie --mode live --max-spend 0.50 # real calls, costs money
```

Live mode needs both keys. `--max-spend` covers the whole run, counting Gemini's free tier as
zero. Reports are saved in `apps/api/benchmarks/results/`.
