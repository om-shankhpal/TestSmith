from app.agents.planner import PlannerService
from app.services.openapi_parser import parse_openapi_document


SAMPLE_SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "TestSmith Demo API",
        "version": "1.0.0",
        "description": "A small API used to verify the AI Planner.",
    },
    "servers": [
        {"url": "https://api.example.com"}
    ],
    "paths": {
        "/health": {
            "get": {
                "summary": "Check API health",
                "description": "Returns the current health status.",
                "responses": {
                    "200": {
                        "description": "API is healthy."
                    }
                },
            }
        }
    },
}


def main():
    print("Parsing sample OpenAPI specification...")
    spec = parse_openapi_document(SAMPLE_SPEC)

    print("Sending one request to the Gemini Planner...")
    plan = PlannerService().generate_plan(spec)

    print("\nSUCCESS: Real Gemini Planner request completed.")
    print(f"API: {plan.api_name}")
    print(f"Version: {plan.api_version}")
    print(f"Generated scenarios: {len(plan.scenarios)}")

    for index, scenario in enumerate(plan.scenarios, start=1):
        print(f"\nScenario {index}")
        print(f"  Type: {scenario.scenario_type}")
        print(f"  Operation: {scenario.method} {scenario.operation_path}")
        print(f"  Description: {scenario.description}")
        print(f"  Expected status: {scenario.expected_status_code}")
        print(f"  Priority: {scenario.priority}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\nLIVE PLANNER REQUEST FAILED")
        print(f"Error type: {type(exc).__name__}")
        print(f"Details: {exc}")
        raise SystemExit(1)
