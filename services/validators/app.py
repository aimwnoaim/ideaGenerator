from libs.schemas.models import ValidationPlanRequest, ValidationPlanResponse
from services.module_api import create_module


def validate(payload: ValidationPlanRequest) -> ValidationPlanResponse:
    return ValidationPlanResponse(
        scorers=["demand_pain", "competition_differentiation", "feasibility", "risk_learning"],
        parallel=True,
    )


app = create_module("M9", "M9 Validation Agents", {"/validate": validate})
