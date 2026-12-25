import json
import unittest

from template_registry import (
    TEMPLATE_DIR,
    apply_design_token,
    resolve_template_id,
    select_template,
)


class TemplateRegistryTests(unittest.TestCase):
    def test_selects_checklist_for_building_permit_request(self):
        template = select_template(
            "Generate a checklist for a building permit",
            "pdf",
        )

        self.assertEqual(template["id"], "pdf_checklist")
        self.assertEqual(template["design_token"], "minimal_mono")

    def test_supports_word_alias_and_selects_planting_plan(self):
        template = select_template("Create a planting plan for native plants", "word")

        self.assertEqual(template["id"], "docx_planting_plan")

    def test_uses_format_default_when_no_keyword_matches(self):
        template = select_template("Create a document", "pptx")

        self.assertEqual(template["id"], "pptx_default_deck")

    def test_selects_location_template_without_rabat_specific_id(self):
        template = select_template("Landscape in Rabat", "pptx")

        self.assertEqual(template["id"], "pptx_landscape_local")

    def test_specific_topic_beats_generic_presentation_keyword(self):
        template = select_template(
            "Create a 5-slide presentation about drought-tolerant plants",
            "pptx",
        )

        self.assertEqual(template["id"], "pptx_plant_palette")

    def test_applies_token_data_without_replacing_token_id(self):
        template = apply_design_token(select_template("checklist", "pdf"))

        self.assertEqual(template["design_token"], "minimal_mono")
        self.assertEqual(template["design"]["id"], "minimal_mono")
        self.assertIn("colors", template["design"])

    def test_explicit_template_id_is_validated_per_format(self):
        self.assertEqual(
            resolve_template_id("pdf_client_summary", "pdf")["id"],
            "pdf_client_summary",
        )
        self.assertEqual(
            resolve_template_id("docx_legal_reference", "word")["id"],
            "docx_legal_reference",
        )
        self.assertEqual(
            resolve_template_id("pptx_client_pitch", "pptx")["id"],
            "pptx_client_pitch",
        )
        self.assertIsNone(resolve_template_id("pdf_missing", "pdf"))
        self.assertIsNone(resolve_template_id("pptx_client_pitch", "pdf"))
        self.assertIsNone(resolve_template_id("default", "pdf"))
        self.assertIsNone(resolve_template_id(None, "pdf"))

    def test_expanded_registry_has_valid_templates_per_format(self):
        registry = json.loads((TEMPLATE_DIR / "registry.json").read_text(encoding="utf-8"))
        tokens = {
            item["id"]
            for item in json.loads(
                (TEMPLATE_DIR / "designTokens.json").read_text(encoding="utf-8")
            )
        }
        blocks = {
            item["id"]: item
            for item in json.loads(
                (TEMPLATE_DIR / "layoutBlocks.json").read_text(encoding="utf-8")
            )
        }

        for format_name in ("pdf", "docx", "pptx"):
            templates = registry[format_name]
            self.assertGreaterEqual(len(templates), 20)
            self.assertEqual(
                len({item["id"] for item in templates}),
                len(templates),
            )
            for template in templates:
                self.assertIn(template["design_token"], tokens)
                self.assertTrue(template["blocks"])
                for block_id in template["blocks"]:
                    self.assertIn(format_name, blocks[block_id]["applicable_to"])

    def test_named_template_families_are_registered(self):
        registry = json.loads((TEMPLATE_DIR / "registry.json").read_text(encoding="utf-8"))
        suffixes = {
            "pdf": (
                "default_memo",
                "client_summary",
                "legal_reference",
                "checklist",
                "site_analysis_report",
            ),
            "docx": (
                "default_memo",
                "client_summary",
                "legal_reference",
                "checklist",
                "site_analysis_report",
            ),
            "pptx": (
                "default_deck",
                "client_pitch",
                "site_analysis_deck",
                "plant_palette",
                "maintenance_plan",
            ),
        }
        for format_name, names in suffixes.items():
            ids = {item["id"] for item in registry[format_name]}
            for name in names:
                self.assertIn(f"{format_name}_{name}", ids)

    def test_selects_maintenance_plan_deck(self):
        template = select_template("Create a maintenance plan deck", "pptx")

        self.assertEqual(template["id"], "pptx_maintenance_plan")


if __name__ == "__main__":
    unittest.main()
