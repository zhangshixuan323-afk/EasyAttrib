def normalize_agent_name(name):
    # Identity is retained; no destructive parenthesis/arrow normalization.
    """Canonicalize supported agent-name spellings for consensus matching."""
    return (name or "").strip()
