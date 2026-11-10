"""Who&When API prompts, extracted verbatim; see licenses/WhoWhen-MIT.txt.

Commit: 1bcbbd96ba563400cededae6189833b8ea59dcae
Source SHA256: 4bb3d5d206b7d044c47109fadac62c7f02b61f0f69696ea0f6b18d21e5cafcfe
Double-brace fields are substituted once; the upstream literal {idx} is retained.
"""

UPSTREAM_COMMIT = "1bcbbd96ba563400cededae6189833b8ea59dcae"


ALL_AT_ONCE = (
    "You are an AI assistant tasked with analyzing a multi-agent "
    "conversation history when solving a real world problem. The problem "
    "is:  {{problem}}\nThe Answer for the problem is: "
    "{{ground_truth}}\nIdentify which agent made an error, at which step, "
    "and explain the reason for the error. Here's the "
    "conversation:\n\n{{chat_content}}\n\nBased on this conversation, please "
    "predict the following:\n1. The name of the agent who made a mistake "
    "that should be directly responsible for the wrong solution to the "
    "real world problem. If there are no agents that make obvious "
    "mistakes, decide one single agent in your mind. Directly output the "
    "name of the Expert.\n2. In which step the mistake agent first made "
    "mistake. For example, in a conversation structured as follows: \n      "
    '      {\n                "agent a": "xx",\n                "agent b": '
    '"xxxx",\n                "agent c": "xxxxx",\n                "agent '
    'a": "xxxxxxx"\n            },\n            each entry represents a '
    "'step' where an agent provides input. The 'x' symbolizes the speech "
    "of each agent. If the mistake is in agent c's speech, the step number "
    "is 2. If the second speech by 'agent a' contains the mistake, the "
    "step number is 3, and so on. Please determine the step number where "
    "the first mistake occurred.\n3. The reason for your prediction.Please "
    "answer in the format: Agent Name: (Your prediction)\n Step Number: "
    "(Your prediction)\n Reason for Mistake: \n"
)
STEP_BY_STEP = (
    "You are an AI assistant tasked with evaluating the correctness of "
    "each step in an ongoing multi-agent conversation aimed at solving a "
    "real-world problem. The problem being addressed is: {{problem}}. The "
    "Answer for the problem is: {{ground_truth}}\nHere is the conversation "
    "history up to the current step:\n{{current_conversation_history}}\nThe "
    "most recent step ({{idx}}) was by '{{agent_name}}'.\nYour task is to "
    "determine whether this most recent agent's action (Step {idx}) "
    "contains an error that could hinder the problem-solving process or "
    "lead to an incorrect solution. Please respond with 'Yes' or 'No' and "
    "provide a clear explanation for your judgment. Note: Please avoid "
    "being overly critical in your evaluation. Focus on errors that "
    "clearly derail the process.Respond ONLY in the format: 1. Yes/No.\n2. "
    "Reason: [Your explanation here]"
)
BINARY_SEARCH = (
    "You are an AI assistant tasked with analyzing a segment of a "
    "multi-agent conversation. Multiple agents are collaborating to "
    "address a user query, with the goal of resolving the query through "
    "their collective dialogue.\nYour primary task is to identify the "
    "location of the most critical mistake within the provided segment. "
    "Determine which half of the segment contains the single step where "
    "this crucial error occurs, ultimately leading to the failure in "
    "resolving the user\u2019s query.\nThe problem to address is as follows: "
    "{{problem}}\nThe Answer for the problem is: {{answer}}\nReview the "
    "following conversation segment {{range_description}}:\n\n{{chat_segment_"
    "content}}\n\nBased on your analysis, predict whether the most critical "
    "error is more likely to be located in the upper half "
    "({{upper_half_desc}}) or the lower half ({{lower_half_desc}}) of this "
    "segment.\nPlease provide your prediction by responding with ONLY "
    "'upper half' or 'lower half'. Remember, your answer should be based "
    "on identifying the mistake that directly contributes to the failure "
    "in resolving the user's query. If no single clear error is evident, "
    "consider the step you believe is most responsible for the failure, "
    "allowing for subjective judgment, and base your answer on that."
)
