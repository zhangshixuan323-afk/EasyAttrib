"""FALAT paper-based reconstructed prompts; see FALAT-NOTICE.txt."""
# ruff: noqa: E501 -- preserve paper prompt wording

TEMPLATES = {
    "external_prior": """# QUESTION
Question: {{context_question}}
Expected answer type: {{context_answer_type}}
Constraints: {{context_constraints}}

# AGENTS
{{context_agents_block}}

# AGENT'S FINAL ANSWER (WRONG)
{{context_final_answer}}

# INSTRUCTIONS
Produce the following sections. Stay observational; do not plan a solution.
===QUESTION_ANALYSIS===
- What is the question asking for? Be precise about the answer type.
- What kind of reasoning is required (e.g., retrieval, calculation, comparison,
cross-referencing, verification)?
- What makes this question hard (e.g., ambiguity, multiple required data points, domain
knowledge)?
===AGENT_ROLES===
For each agent, describe:
- What domain expertise they bring
- What they are equipped to do vs. what falls outside their stated role
- What a competent agent in this role should be expected to catch or verify
===ERROR_SIGNALS===
Based on the question type and the observed wrong final answer, what patterns should we
watch for when reading the trajectory?
Examples of error signals:
- Data truncation (incomplete lists, pagination, "showing N of M")
- Cross-reference with incomplete data on one or both sides
- Fabricated data (values that appear without a retrieval or calculation source)
- Domain confusion (agent working outside its expertise)
- Verification theater (agent "confirms" by restating, not by checking)
- Wrong entity / wrong time period / off-by-one errors
- Placeholder values used as real data
List 3-5 specific signals tailored to this question.""",
    "hierarchy": """# CONTEXT ANALYSIS (your lens for reading this trajectory)
{{context_analysis}}

# TASK CONTEXT
Question: {{context_question}}
Expected answer type: {{context_answer_type}}
Constraints: {{context_constraints}}
Agents involved:
{{context_agents_block}}
Agent's final answer: {{context_final_answer}}

Step-to-Agent index ({{context_num_steps}} steps total):
{{step_index}}

# FULL TRAJECTORY ({{context_num_steps}} steps)
{{steps_block}}

# INSTRUCTIONS
Using the context analysis as your lens, read the trajectory and produce three memory
documents. Focus on what is surprising, suspicious, or inconsistent, not on confirming
expectations.
===HIGH_LEVEL===
Write 4-6 bullet points covering:
- What is the task asking?
- What did the agents answer?
- What overall strategy did the agents follow?
- What looks wrong at a glance?
- Which agent handled the most critical work?
===MID_LEVEL===
Write one entry per key moment. Skip all routine steps.
For each key moment:
### Step N (AgentName)
What happened and why it matters. (2-3 sentences max)
Include a step if:
- It computed or chose a value that feeds into the final answer
- It made a decision that changed the trajectory's direction
- Something looks wrong, suspicious, or surprising
- It introduced NEW information
- It matches an error signal from the context analysis
===LOW_LEVEL===
Write one entry per suspicious or critical step.
For each entry:
### Step N (AgentName)
- Exact values computed or used
- Data provenance
- Data completeness
- Assumptions made
- What specifically looks wrong or risky
- What inputs this step received and whether they were correct""",
    "dependency": """# HIERARCHICAL REPRESENTATION
## High Level
{{trim_text_high_level_9000}}

## Candidate Steps / Key Moments
{{trim_text_mid_level_12000}}

## Supporting Evidence
{{trim_text_low_level_14000}}

# STEP INDEX (all {{num_steps}} steps, condensed)
{{trim_text_step_index_12000}}

# CANDIDATE STEP SET C
Only construct typed dependencies among these candidate steps unless a non-candidate
step is needed as a one-sentence bridge in the Value Flow: [{{candidate_line}}]

# INSTRUCTIONS
Analyze how the candidate steps depend on one another. Your goal is to determine which
candidates may have introduced, propagated, transformed, or eliminated a deviation that
affects the final output.
For each ordered pair of candidate steps in C in temporal order:
1. Determine whether the later step depends on the earlier step's output, decision, or
assumption.
2. Assign one transition label from the set below.
3. State briefly how the later step relates to the earlier step and whether this
relation suggests source, propagation, correction, redundancy, or irrelevance.
# OUTPUT FORMAT
Write a single markdown document with the following sections:
## Typed Dependencies
For every ordered pair of candidate steps X < Y:
### Step X -> Step Y
- Type: follow_up | redundancy | no_influence | error_shift | correction | dead_end
- Relationship: 1 sentence on how Y depends on X.
# TRANSITION LABELS
- follow_up: step Y builds on the output, decision, or assumption introduced by step
X. If step X is already corrupted, treat step Y as a downstream carrier.
- redundancy: step Y repeats, restates, or rechecks information already provided by
step X without adding new evidence or changing the trajectory.
- no_influence: step Y does not consume or depend on the output of step X.
- error_shift: step Y introduces a new deviation, shifts the trajectory away from the
expected path, or transforms an upstream issue at step X into a different downstream
error.
- correction: step Y fixes, compensates for, or invalidates a deviation introduced by
step X.
- dead_end: step X leads to an output that is not consumed by step Y or by the final
answer.
## Candidate-Pruning Summary
Summarize which candidates remain plausible error sources or downstream carriers
whose effects can still reach the final output, and which candidates can be pruned as
redundant, corrected, unrelated, or dead ends.
## Value Flow
Describe how information and decisions propagate from retained candidates toward the
final output. If the chain is incomplete or broken, state where and why.""",
    "high_confidence": """# TASK CONTEXT
Question: {{context_question}}
Expected answer type: {{context_answer_type}}
Final answer given: {{context_final_answer}}
Agents:
{{context_agents_block}}
Step-to-Agent mapping:
{{context_step_index}}

# TRAJECTORY REPRESENTATION
## Big Picture
{{trim_text_high_level_10000}}
## Key Moments
{{trim_text_mid_level_15000}}
{{trim_text_transitions_section_12000}}

# REFINED CANDIDATE SET C_PRIME
Choose only from these retained candidate steps: [{{candidate_line}}]

# INSTRUCTIONS
Identify up to {{top_k}} steps most likely to contain the decisive error. Use the step-to-agent
mapping to assign the correct agent to each step. Rank the candidates by likelihood,
with the most suspicious step first.
Output only the JSON object.
Expected JSON schema:
{{schema}}""",
    "verification": """# TASK CONTEXT
Question: {{context_question}}
Final answer given: {{context_final_answer}}
Step-to-Agent mapping:
{{context_step_index}}

# CANDIDATES TO VERIFY
{{candidates_block}}

# TYPED DEPENDENCIES
{{dependencies}}

# CANDIDATE VERIFICATION CONTEXTS
Each candidate is paired with its bounded raw execution window [i-1, i, i+1], typed
transitions involving that candidate, and linked M_lo evidence from the low-level
trajectory representation.
{{verification_context_block}}

# INSTRUCTIONS
For each candidate, evaluate the following three criteria:
1. Error independence. Does this step introduce the error, or merely inherit it from an
upstream fault? Use the typed dependency structure to trace whether the candidate is an
error source or a downstream carrier.
2. Counterfactual sufficiency. If this step's output, decision, or assumption were
corrected, would the final answer recover the expected output while keeping prior steps
fixed and allowing subsequent steps to adapt?
3. Temporal precedence. Among candidates satisfying the above criteria, prefer the
earliest step.
Select the candidate
that best satisfies these conditions and return the decisive error together with supporting
reasoning.
Output only the JSON object.
Expected JSON schema:
{{schema}}""",
    "local_research": """# TASK CONTEXT
Question: {{context_question}}
Final answer given: {{context_final_answer}}
Agents: {{context_agents_block}}
Total steps: {{context_total_steps}}

# PRELIMINARY DIAGNOSIS
Predicted decisive error: Step {{predicted_step}} by {{predicted_agent}} -- {{predicted_desc}}
Backward chain: {{backward_chain}}

# LOCAL RE-SEARCH CANDIDATES
This set contains only the bounded local neighborhood [t-2, t+2] around the
preliminary diagnosis. High-confidence candidates outside this local window are not
eligible for the final local re-search verdict.
{{candidates_block}}

# ROLE DEFINITIONS
For each step X in the local window, assign one of the following roles:
- ROOT_CAUSE: step X independently introduces the decisive error, such that correcting
it would change the final output.
- PROPAGATION: step X consumes an upstream error and carries it into downstream
reasoning or output.
- SYMPTOM: step X reflects an existing error without materially contributing to
downstream computation.
- CONTRIBUTING: step X is independently problematic but is not by itself sufficient to
change the final output.

# INSTRUCTIONS
## Step A: FOR-AND-AGAINST
For each step in the local window:
1. give 1-2 arguments for it being the decisive error;
2. give 1-2 arguments against it being the decisive error;
3. assign a suspicion score in [0,1];
4. assign one role: ROOT_CAUSE, SYMPTOM, PROPAGATION, or CONTRIBUTING.
Be critical. Do not simply confirm the current diagnosis; challenge it against nearby
alternatives.
## Step B: COUNTERFACTUAL TEST
For the top-3 candidates by suspicion score:
- If only this step were corrected, would the final answer become correct?
- Provide one sentence of reasoning.
## Step C: FINAL VERDICT
Based on Steps A and B, select the step with the highest suspicion score that also passes
the counterfactual test. Produce a ranked list of all local candidates and return either
CONFIRM or REVISE.
# OUTPUT FORMAT
{{schema}}
Output only the JSON object.""",
}
