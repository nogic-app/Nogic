"""Generate and merge 200 deterministic programmatic golden cases."""

from generate_data_cases import la_cases, plant_cases
from generate_route_api_cases import api_cases, routing_cases
from qa_generation import GOLDEN_DIR, merge_write


def main() -> None:
    GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    generated = {
        "plant_rag": plant_cases(),
        "la_knowledge": la_cases(),
        "routing": routing_cases(),
        "external_apis": api_cases(),
    }
    for category, cases in generated.items():
        merge_write(category, cases)
    total = sum(len(cases) for cases in generated.values())
    if total != 200:
        raise RuntimeError(f"Expected 200 programmatic tests, generated {total}.")
    print(f"Generated {total} programmatic tests.")


if __name__ == "__main__":
    main()
