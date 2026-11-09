"""A statically checked example of the public method/context contract."""

from easyattrib.schema import Case, Context, Method, Model, Prediction
from easyattrib.models import MockModel


class TypedMethod:
    name = "typed-example"
    version = "1"

    def configuration(self) -> dict:
        return {}

    def predict(self, case: Case, ctx: Context) -> Prediction:
        eligible = [event for event in case.events if event.attributable]
        event = ctx.rng.choice(eligible)
        return Prediction(event.actor, event.id, details={"selected": True})


method: Method = TypedMethod()
model: Model = MockModel()
