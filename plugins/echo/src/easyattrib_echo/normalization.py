def normalize_agent_name(name):
    # Identity is retained; no destructive parenthesis/arrow normalization.
    return (name or "").strip()

