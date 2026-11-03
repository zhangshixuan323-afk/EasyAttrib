"""A2P prompt adapted from ResearAI/A2P (MIT; see UPSTREAM_LICENSE).

Source: Automated_FA/Lib/utils.py at
7953d780c85054721a7b4bf246bcf60a16bb28af.
The caller supplies the full numbered conversation. The method adds the optional
reference task answer according to the experiment protocol.
"""

UPSTREAM_COMMIT = "7953d780c85054721a7b4bf246bcf60a16bb28af"
PROMPT_VERSION = "a2p-paper-full-v1"
SYSTEM_PROMPT = "You are a helpful assistant skilled in analyzing conversations."


def construct_a2p_prompt(problem: str, numbered_conversation: str) -> str:
    """Keep the official reasoning and output instructions, without an answer."""
    return (
        "You are an AI assistant performing failure analysis on a multi-agent conversation using the A2P (Abduct-Act-Predict) scaffolding framework. "
        "Multiple agents collaborated to solve a problem but produced an incorrect solution. "
        "Your task is to identify the root cause of failure using structured causal inference.\n\n"
        f"PROBLEM: {problem}\n\n"
        "CONVERSATION HISTORY:\n"
        f"{numbered_conversation}\n\n"
        "A2P SCAFFOLDING INSTRUCTIONS:\n"
        "Apply the A2P framework to identify the critical error through three sequential steps:\n\n"
        "STEP 1 - ABDUCTION (Infer Hidden Root Causes):\n"
        "For each agent's potentially problematic action, infer the hidden causal factors:\n"
        "- What knowledge gaps, misinterpretations, or flawed assumptions explain their behavior?\n"
        "- What latent variables (beliefs, misconceptions, missing information) led to their decision?\n"
        "- Identify the agent whose error represents the most plausible root cause of failure\n\n"
        "STEP 2 - ACTION (Define Minimal Corrective Intervention):\n"
        "For the identified critical error:\n"
        "- What specific action should the agent have taken instead?\n"
        "- Define the minimal, concrete intervention that addresses the root cause\n"
        "- How exactly would the correct action differ from what they actually did?\n\n"
        "STEP 3 - PREDICTION (Simulate Counterfactual Trajectory):\n"
        "Test the causal hypothesis by simulating the intervention:\n"
        "- Predict the next 3-5 conversational turns if the correct action had been taken\n"
        "- Would this counterfactual trajectory lead to the correct answer?\n"
        "- Trace the causal chain: intervention → intermediate effects → final success/failure\n\n"
        "FINAL ATTRIBUTION:\n"
        "Based on your A2P analysis, identify:\n"
        "1. The agent whose error is the decisive root cause of failure\n"
        "2. The step number where this critical error first occurred\n"
        "3. A clear explanation of the causal mechanism linking the error to failure\n\n"
        "CRITICAL OUTPUT FORMAT - You MUST respond EXACTLY as follows:\n"
        "Agent Name: [Agent name only]\n"
        "Step Number: [Number only]\n"
        "Reason for Mistake: [Your A2P-based explanation in under 150 words, focusing on the counterfactual reasoning]\n\n"
        "Remember: Use A2P scaffolding to perform rigorous counterfactual inference. The error you identify must be "
        "the decisive factor that, if corrected through your defined intervention, would change the outcome from failure to success."
    )
