"""Generate routing and external API cases for the programmatic golden set."""

from typing import Any

from qa_generation import DATA_DIR, load_data, make_case


def routing_cases() -> list[dict[str, Any]]:
    cases = []
    groups = [
        (
            "law",
            [
                "What Moroccan planning law governs building permits?",
                "Which Moroccan law covers zoning and land use?",
                "What legal rules apply to setbacks in Morocco?",
                "Find the applicable Moroccan building permit requirements.",
                "Which legislation controls protected zones in Morocco?",
                "What Moroccan planning regulations apply to public space?",
                "Can you check the law for a Moroccan urban development?",
                "Which law should I consult about land-use approval in Morocco?",
            ],
            ["law_library"],
        ),
        (
            "plant",
            [
                f"What are the water and sun needs of {name}?"
                for name in (
                    "Rosmarinus officinalis",
                    "Lavandula stoechas",
                    "Pistacia lentiscus",
                    "Olea europaea",
                    "Ceratonia siliqua",
                    "Capparis spinosa",
                    "Argania spinosa",
                    "Tetraclinis articulata",
                )
            ],
            ["plant_table"],
        ),
        (
            "site",
            [
                f"Analyze the landscape site at {place}, Casablanca, including "
                "walking access and nearby facilities."
                for place in (
                    "Anfa Park",
                    "Parc de la Ligue Arabe",
                    "Jardin Murdoch",
                    "Parc Sindibad",
                    "Parc Isesco",
                    "Jardin du Habbous",
                    "Parc de la Villa des Arts",
                    "Parc de Bouskoura",
                )
            ],
            ["internet"],
        ),
        (
            "general",
            [
                "Explain how evapotranspiration affects a garden.",
                "Give me a short overview of landscape architecture.",
                "What is the difference between a shrub and a tree?",
                "Suggest a simple way to organize a design presentation.",
                "Explain why shade matters in a public plaza.",
                "What does biodiversity mean in a city park?",
                "Describe a basic maintenance schedule for a garden.",
                "How can a landscape plan communicate circulation?",
            ],
            [],
        ),
    ]
    for intent, prompts, requires in groups:
        for index, prompt in enumerate(prompts, 1):
            workers = (
                ["supervisor", "librarian"]
                if intent in {"law", "plant"}
                else ["supervisor"]
            )
            cases.append(
                make_case(
                    f"routing_{intent}_{index:02}",
                    "routing",
                    prompt,
                    requires,
                    {"type": "worker_routed", "workers_invoked": workers},
                    ["routing", intent],
                )
            )

    document_prompts = (
        ("Create a short PDF site analysis memo for Anfa Park.", "pdf"),
        ("Prepare a Word planting maintenance plan for a Casablanca garden.", "word"),
        ("Make an Excel plant budget for a drought-tolerant courtyard.", "excel"),
        ("Create a PPTX plant palette for a public garden in Rabat.", "pptx"),
        ("Generate a PDF legal reference for a landscape project.", "pdf"),
        ("Write a Word client summary for a park renovation.", "word"),
        ("Build an Excel water-use calculator for a garden.", "excel"),
        ("Make a PPTX site analysis presentation for Casablanca.", "pptx"),
    )
    for index, (prompt, skill) in enumerate(document_prompts, 1):
        cases.append(
            make_case(
                f"routing_document_{index:02}",
                "routing",
                prompt,
                ["architect_model"],
                {
                    "type": "worker_routed",
                    "workers_invoked": ["supervisor", "architect"],
                },
                ["routing", "document"],
                skill=skill,
            )
        )
    return cases


def api_cases() -> list[dict[str, Any]]:
    cases = []
    weather_prompts = (
        "What's the weather in Rabat?",
        "Give me today's forecast for Rabat.",
        "What is the current temperature in Rabat?",
        "Will it rain in Rabat today?",
        "Tell me the weather conditions in Rabat now.",
        "Show today's high and low for Rabat.",
        "Is Rabat warm today? Include the forecast.",
        "Give me a current weather update for Rabat.",
    )
    for index, prompt in enumerate(weather_prompts, 1):
        cases.append(
            make_case(
                f"api_weather_{index:02}",
                "external_apis",
                prompt,
                ["internet"],
                {
                    "type": "api_response",
                    "must_contain": ["°C"],
                    "attribution": ["Open-Meteo", "CC BY 4.0"],
                },
                ["api", "weather"],
            )
        )

    table_names = {
        str(row["latin_name"]).casefold() for row in load_data(DATA_DIR / "plants.json")
    }
    fallback = next(
        (
            name
            for name in (
                "Ginkgo biloba",
                "Wollemia nobilis",
                "Metasequoia glyptostroboides",
                "Sequoiadendron giganteum",
            )
            if name.casefold() not in table_names
        ),
        None,
    )
    if fallback is None:
        raise ValueError("No GBIF fallback species is absent from plants.json.")
    gbif_prompts = (
        f"/plant {fallback}",
        f'/plant "{fallback}"',
        f"/plant {fallback.lower()}",
        f"/plant {fallback.upper()}",
        f"/plant '{fallback}'",
        f"/plant {fallback} ",
    )
    for index, prompt in enumerate(gbif_prompts, 1):
        cases.append(
            make_case(
                f"api_gbif_{index:02}",
                "external_apis",
                prompt,
                ["internet", "plant_table"],
                {
                    "type": "api_response",
                    "must_contain": ["GBIF"],
                    "attribution": ["GBIF", "CC BY 4.0"],
                },
                ["api", "gbif", "fallback"],
            )
        )

    site_prompts = (
        "/site Anfa Park",
        "/site Anfa Park Casablanca",
        "/site Anfa Park, Casablanca",
        "/site Anfa Park in Casablanca",
        "/site Anfa Park Morocco",
        "/site Anfa Park, Morocco",
    )
    for index, prompt in enumerate(site_prompts, 1):
        cases.append(
            make_case(
                f"api_site_{index:02}",
                "external_apis",
                prompt,
                ["internet"],
                {
                    "type": "api_response",
                    "must_contain": ["lat", "lon"],
                    "attribution": ["OpenStreetMap"],
                    "must_have_coordinates": True,
                    "must_have_map": True,
                },
                ["api", "site", "osm"],
            )
        )
    return cases
