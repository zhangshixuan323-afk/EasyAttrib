from pathlib import Path

from easyattrib import resume

RUN = "01-baseline"
REPLAY_UNCERTAIN = False

if __name__ == "__main__":
    resume(
        RUN,
        root=Path(__file__).with_name("runs"),
        retry_failed=REPLAY_UNCERTAIN,
        replay_uncertain=REPLAY_UNCERTAIN,
    )
