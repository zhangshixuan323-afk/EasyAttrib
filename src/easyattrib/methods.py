"""Paper-method control flow. No shared compression, candidate filtering or repair LLM."""
from dataclasses import dataclass
import re
from .schema import Prediction
from .models import ParseError

WW_PAPER = "https://arxiv.org/html/2505.00212v2"
A2P_PAPER = "https://arxiv.org/html/2509.10401v2"


def render(case, start=0, end=None, numbered=True):
    end = len(case.events) if end is None else end
    return "\n".join((f"Step {i} - " if numbered else "") + f"{e.actor}: {e.text}"
                     for i, e in enumerate(case.events) if start <= i < end)


def task_text(case):
    value = f"PROBLEM: {case.question}\n"
    if case.context:
        value += f"SYSTEM CONTEXT:\n{case.context}\n"
    if case.reference_answer is not None:
        value += f"CORRECT TASK ANSWER: {case.reference_answer}\n"
    return value


def parse_attribution(text, case):
    agent = re.search(r"(?:^|\n)\s*Agent Name:\s*([^\r\n]+)", text, re.I)
    step = re.search(r"(?:^|\n)\s*Step Number:\s*(\d+)\s*(?:\r?\n|$)", text, re.I)
    reason = re.search(r"Reason for Mistake:\s*(.+)", text, re.I | re.S)
    if not agent or not step or not reason:
        raise ParseError("Expected Agent Name, Step Number and Reason for Mistake")
    index = int(step[1])
    if not 0 <= index < len(case.events):
        raise ParseError("Predicted step is outside the input trace")
    return Prediction(agent[1].strip(), case.events[index].id, reason[1].strip())


def messages(system, prompt):
    return [{"role": "system", "content": system}, {"role": "user", "content": prompt}]


@dataclass(frozen=True)
class Random:
    name: str = "random"
    version: str = "1"

    def predict(self, case, ctx):
        events = [e for e in case.events if e.attributable]
        actors = sorted({e.actor for e in events})
        return Prediction(ctx.rng.choice(actors), ctx.rng.choice(events).id,
                          "Independent uniform actor and event draws.")


@dataclass(frozen=True)
class AllAtOnce:
    name: str = "all_at_once"
    version: str = "whowhen-paper-v2-1"

    def predict(self, case, ctx):
        # Paper appendix G.1 uses actor-prefixed full conversation and explains zero-based steps.
        prompt = ("You are an AI assistant tasked with analyzing a multi-agent conversation history.\n"
                  + task_text(case) + "CONVERSATION HISTORY:\n" + render(case, numbered=False)
                  + "\nIdentify the single agent directly responsible for the wrong solution and the step where it first made the decisive mistake. "
                  "Each conversation entry is one step, starting at 0. If no obvious error is evident, choose the most responsible agent. "
                  "Explain the reason. Respond in this format:\nAgent Name: <name>\nStep Number: <number>\nReason for Mistake: <explanation>")
        return parse_attribution(ctx.chat(messages("You are a helpful assistant skilled in analyzing conversations.", prompt)), case)


@dataclass(frozen=True)
class StepByStep:
    name: str = "step_by_step"
    version: str = "whowhen-paper-v2-1"

    def predict(self, case, ctx):
        for i, event in enumerate(case.events):
            prompt = (task_text(case) + "Here is the conversation history up to the current step:\n"
                      + render(case, end=i+1) + f"\nThe most recent step ({i}) was by '{event.actor}'.\n"
                      "Determine whether this most recent action contains an error that could derail the problem-solving process. "
                      "Avoid being overly critical. Respond ONLY in the format: 1. Yes/No.\n2. Reason: <explanation>")
            answer = ctx.chat(messages("You are a precise step-by-step conversation evaluator.", prompt))
            match = re.match(r"\s*(?:1\.\s*)?(yes|no)\b", answer, re.I)
            if not match:
                raise ParseError("Step-by-step requires an explicit Yes or No")
            if match[1].lower() == "yes":
                return Prediction(event.actor, event.id, answer)
        return Prediction.abstain()


@dataclass(frozen=True)
class BinarySearch:
    name: str = "binary_search"
    version: str = "whowhen-paper-v2-1"

    def predict(self, case, ctx):
        start, end, decisions = 0, len(case.events)-1, []
        while start < end:
            middle = (start+end)//2
            prompt = (task_text(case) + f"Review conversation segment from step {start} to step {end}:\n"
                      + render(case, start, end+1, numbered=False)
                      + f"\nWhich half contains the single most critical mistake: upper half (steps {start} to {middle}) "
                      f"or lower half (steps {middle+1} to {end})? Respond ONLY 'upper half' or 'lower half'. "
                      "If no clear error is evident, choose the half most responsible for task failure.")
            answer = ctx.chat(messages("You specialize in localizing errors in conversation segments.", prompt))
            upper, lower = "upper half" in answer.lower(), "lower half" in answer.lower()
            # Published implementation randomly selects a half when the decision is ambiguous.
            selected = upper if upper != lower else bool(ctx.rng.randrange(2))
            decisions.append({"start": start, "end": end, "response": answer, "ambiguous": upper == lower, "upper": selected})
            if selected:
                end = middle
            else:
                start = middle+1
        event = case.events[start]
        return Prediction(event.actor, event.id, "Located by binary interval search.", details={"decisions": decisions})


@dataclass(frozen=True)
class A2P:
    name: str = "a2p"
    version: str = "a2p-paper-v2-1"

    def predict(self, case, ctx):
        from .a2p_prompt import construct_a2p_prompt, SYSTEM_PROMPT
        prompt = construct_a2p_prompt(case.question, render(case))
        additions = ""
        if case.context:
            additions += f"SYSTEM CONTEXT:\n{case.context}\n\n"
        if case.reference_answer is not None:
            additions += f"CORRECT ANSWER: {case.reference_answer}\n\n"
        prompt = prompt.replace("CONVERSATION HISTORY:\n", additions + "CONVERSATION HISTORY:\n", 1)
        return parse_attribution(ctx.chat(messages(SYSTEM_PROMPT, prompt)), case)


def get_method(name):
    classes = {c.name: c for c in (Random, AllAtOnce, StepByStep, BinarySearch, A2P)}
    if name == "echo":
        try:
            from easyattrib_echo import Echo
        except ImportError:
            raise ImportError("Install the companion package: pip install ./plugins/echo") from None
        return Echo()
    if name not in classes:
        raise ValueError(f"Unknown method {name!r}")
    return classes[name]()

