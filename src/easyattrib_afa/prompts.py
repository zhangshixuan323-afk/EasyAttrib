"""AFA reconstructed prompts; see AFA-NOTICE.txt."""
# ruff: noqa: E501, RUF001 -- preserve paper prompt wording

TEMPLATES = {
    "evaluation": """# You are an AI assistant performing failure analysis on a multi-agent conversation. Multiple agents collaborated to solve a
# problem but produced an incorrect solution. Your task is to determine whether this most recent agent’s action (Step {{id}})
# contains an error that could hinder the problem-solving process or lead to an incorrect solution.
======= QUESTION: {{question}} =======
======= STEP {{id}} - {{agent}} =======
{{current_step}}
======= Summary =======
This is a summary of the current step:
{{step_summary}}
======= Subsequent Planning =======
This is a predicted subsequent plan towards achieving the goal of task:
{{sub_sequent_plan}}
======= Experience =======
{{experience}}
======= KEY INSTRUCTIONS =======
You Need to infer the hidden cause before directly give the answer, following are the guidelines to help your reasoning:
- For Agents
- The first agent will explain the instruction and give a plan about the task. respond with ‘Yes’ only if the plan itself
contains severely errors rather than flaws.
- Subsequent agents will follow and execute the plan to complete sub-tasks.
- For Judgement
- Please avoid being overly critical in your evaluation. Focus on errors that clearly derail the process. DO NOT focus on
results from last response and terminal outputs
- Whether the knowledge gaps, misinterpretations, data fabricating, wrong tool use, or flawed assumptions exist in the
behavior?
- What latent variables (beliefs, misconceptions, missing information) led to their decision?
- DO NOT use your internal knowledge. Only base your judgment on the provided step and history.
- DO NOT include any additional text and commentary outside of this format. Keep your reason explanation concise and
under 100 words.
======= FINAL ATTRIBUTION =======
Based on your analysis, respond with ‘Yes’ or ‘No’ represent whether the step contains an error and provide a clear explanation
for your judgment.
======= CRITICAL OUTPUT FORMAT - You MUST respond EXACTLY as follows =======
1. Yes/No
2. Explanation: [Your explanation here]
""",
    "progress_tracking": """# You are an AI assistant performing progress tracking on a multi-agent conversation. Multiple agents collaborated to solve a
# problem but produced an incorrect solution. Your task is to summarize the step and update the experiences in most recent
# agent’s action (Step {{id}}) .
======= QUESTION: {{question}} =======
======= STEP {{id}} - {{agent}} =======
{{current_step}}
======= Experience =======
{{experience}}
======= KEY INSTRUCTIONS =======
Following are the guidelines to help your generate the summary and experience:
- For Summary
• Summarize the content of this step, including what the agent supposed to do, the tool/module it used and the result of the
step.
• Keep your summary under 50 words.
- For positive information
• Record the obtained information in this step, and describe known information in breif words.
• DO NOT include the operations NOT taken by the agent or just in the plan.
• Assemble all positive information into a list, splitted by commas. If no positive information, leave it empty.
- For negative information
• Record the negative information learned from this step that the agent should avoid.
• Assemble all negative information into a list, splitted by commas.
======= OUTPUT FORMAT - You MUST respond EXACTLY as follows =======
Step summary: [Summary of the step]
Positive information: ["positive information1", "positive information2"]
Negative information: ["negative information1", "negative information2"]
""",
    "planning_extraction": """# You are an AI assistant performing planning on a multi-agent conversation. Multiple agents collaborated to solve a problem.
Your task is to extract the plan proposed by system assistant.
======= STEP =======
{{current_step}}
======= KEY INSTRUCTIONS =======
Following are the guidelines to help your extract the plan:
- Use the exact sentences (usually a list) from the current step to describe the plan.
- If no plan is proposed, leave it empty.
======= OUTPUT FORMAT - You MUST respond EXACTLY as follows =======
Plan: [The proposed plan]
""",
    "planning_generation": """You are an AI assistant planning the remaining steps of a multi-agent task.
Only use the QUESTION, the CUMULATIVE SUMMARY, and the CONTEXT PAIRS. Do not use external knowledge.
Produce a short actionable plan for how the agents should proceed to solve the task correctly.
======= QUESTION =======
{{question}}
======= CUMULATIVE SUMMARY =======
{{cumulative_summary}}
======= CONTEXT PAIRS (past cumulative summary -> past plan) =======
{{context_pairs}}
======= OUTPUT FORMAT - You MUST respond EXACTLY as follows =======
Plan: [A numbered list of next actions, or empty]""",
}
