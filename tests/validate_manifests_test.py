#!/usr/bin/env python3
"""Regression tests for the stdlib manifest schema validator."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import tempfile  # noqa: E402

from validate_manifests import validate_against_schema, validate_agent_tools  # noqa: E402


class ManifestSchemaValidationTest(unittest.TestCase):
    path = Path("fixture.json")
    schema = {
        "type": "object",
        "required": ["name", "schema", "keywords", "author"],
        "properties": {
            "name": {"type": "string", "pattern": "^[a-z-]+$"},
            "schema": {"const": "v1"},
            "keywords": {"type": "array", "items": {"type": "string"}},
            "author": {
                "type": "object",
                "required": ["name"],
                "properties": {"name": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        "additionalProperties": False,
    }
    valid = {
        "name": "compose-preview",
        "schema": "v1",
        "keywords": ["compose", "preview"],
        "author": {"name": "Yuri Schimke"},
    }

    def validate(self, value: object, schema: object | None = None) -> None:
        validate_against_schema(value, schema or self.schema, manifest_path=self.path)

    def assert_invalid(self, value: object, message: str) -> None:
        with self.assertRaisesRegex(ValueError, message):
            self.validate(value)

    def test_accepts_manifest_matching_all_declared_constraints(self) -> None:
        self.validate(self.valid)

    def test_enforces_required_const_pattern_and_additional_properties(self) -> None:
        self.assert_invalid({**self.valid, "author": {}}, "missing required fields: name")
        self.assert_invalid({**self.valid, "schema": "v2"}, "must equal 'v1'")
        self.assert_invalid({**self.valid, "name": "Compose Preview"}, "does not match")
        self.assert_invalid({**self.valid, "unexpected": True}, "additional properties")

    def test_enforces_array_item_and_nested_object_types(self) -> None:
        self.assert_invalid({**self.valid, "keywords": ["compose", 3]}, r"keywords\[1\].*string")
        self.assert_invalid({**self.valid, "author": {"name": 3}}, r"author.name.*string")

    def test_rejects_schema_keywords_the_validator_would_ignore(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported schema keywords.*minLength"):
            self.validate("x", {"type": "string", "minLength": 2})

    def test_const_comparison_preserves_json_types_recursively(self) -> None:
        with self.assertRaisesRegex(ValueError, "must equal 1"):
            self.validate(True, {"const": 1})
        with self.assertRaisesRegex(ValueError, "must equal"):
            self.validate({"x": True}, {"const": {"x": 1}})

        self.validate(1.0, {"const": 1})

    def test_integer_accepts_integral_json_numbers_but_not_boolean_or_fractional_values(self) -> None:
        self.validate(1, {"type": "integer"})
        self.validate(1.0, {"type": "integer"})

        with self.assertRaisesRegex(ValueError, "must have type integer"):
            self.validate(True, {"type": "integer"})
        with self.assertRaisesRegex(ValueError, "must have type integer"):
            self.validate(1.5, {"type": "integer"})
        with self.assertRaisesRegex(ValueError, "must have type integer"):
            self.validate(float("inf"), {"type": "integer"})

    def test_pattern_only_applies_to_string_instances(self) -> None:
        self.validate(3, {"pattern": "x"})
        self.validate({"x": 1}, {"pattern": "x"})

        with self.assertRaisesRegex(ValueError, "does not match"):
            self.validate("other", {"pattern": "^x$"})
        with self.assertRaisesRegex(ValueError, "must have type string"):
            self.validate(3, {"type": "string", "pattern": "x"})

    def test_pattern_uses_ecmascript_anchor_and_ascii_shorthand_semantics(self) -> None:
        self.validate("a", {"pattern": "^a$"})
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.validate("a\n", {"pattern": "^a$"})

        self.validate("1", {"pattern": r"^\d$"})
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.validate("١", {"pattern": r"^\d$"})

    def test_rejects_pattern_constructs_without_portable_ecmascript_semantics(self) -> None:
        for pattern in (
            ".",
            r"\s",
            r"\B",
            r"\-",
            "]",
            "[]]",
            "[^]]",
            "[a]]",
            "(group)",
            "a{1,2}",
            "a++",
            "a*+",
            "a?+",
        ):
            with self.subTest(pattern=pattern):
                with self.assertRaisesRegex(ValueError, "invalid pattern"):
                    self.validate("anything", {"pattern": pattern})

        for pattern, value in (
            ("a*?", "a"),
            ("a+?", "a"),
            ("a??", "a"),
            (r"[\-]", "-"),
            ("[^a]", "b"),
        ):
            with self.subTest(pattern=pattern):
                self.validate(value, {"pattern": pattern})

    def test_rejects_unsupported_keywords_in_unvisited_child_schemas(self) -> None:
        schemas_and_values = [
            (
                {
                    "type": "object",
                    "properties": {"optional": {"type": "string", "minLength": 2}},
                },
                {},
            ),
            ({"type": "array", "items": {"type": "string", "minLength": 2}}, []),
            (
                {
                    "type": "object",
                    "additionalProperties": {"type": "string", "minLength": 2},
                },
                {},
            ),
        ]

        for schema, value in schemas_and_values:
            with self.subTest(schema=schema):
                with self.assertRaisesRegex(ValueError, "unsupported schema keywords.*minLength"):
                    self.validate(value, schema)


class AgentToolNamesTest(unittest.TestCase):
    plugins = [
        {"name": "compose-catalogs", "mcp": [{"name": "compose-preview-catalog", "kind": "http"}]},
        {
            "name": "compose-preview",
            "mcp": [
                {"name": "compose-preview-mcp", "kind": "stdio"},
                {"name": "compose-preview-catalog", "kind": "http"},
            ],
        },
    ]

    def check(self, *tools: str) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agent.md"
            path.write_text(
                "---\nname: agent\ntools: " + json.dumps(list(tools)) + "\n---\n\nBody\n",
                encoding="utf-8",
            )
            validate_agent_tools(path, self.plugins)

    def test_accepts_advertised_names(self) -> None:
        self.check(
            "Read",
            "mcp__plugin_compose-catalogs_compose-preview-catalog__catalog_render_preview",
            "mcp__plugin_compose-catalogs_compose-preview-catalog__ui_builder_check_design",
            "mcp__plugin_compose-catalogs_compose-preview-catalog__status",
            "mcp__plugin_compose-preview_compose-preview-mcp__render_preview",
            "mcp__plugin_compose-preview_compose-preview-catalog__catalog_render_preview",
        )

    def test_rejects_unprefixed_hosted_catalog_tool(self) -> None:
        with self.assertRaisesRegex(ValueError, "catalog_render_preview"):
            self.check("mcp__plugin_compose-catalogs_compose-preview-catalog__render_preview")
        with self.assertRaisesRegex(ValueError, "catalog_render_preview"):
            self.check("mcp__plugin_compose-preview_compose-preview-catalog__render_preview")

    def test_rejects_tool_the_local_server_lacks(self) -> None:
        with self.assertRaisesRegex(ValueError, "local compose-preview server"):
            self.check("mcp__plugin_compose-preview_compose-preview-mcp__list_previews")
        with self.assertRaisesRegex(ValueError, "local compose-preview server"):
            self.check("mcp__plugin_compose-preview_compose-preview-mcp__catalog_render_preview")

    def test_rejects_unknown_server(self) -> None:
        with self.assertRaisesRegex(ValueError, "no MCP server"):
            self.check("mcp__plugin_compose-preview_other__render_preview")


class AntigravityGenerationTests(unittest.TestCase):
    def test_manifest_includes_logo_when_bundled(self) -> None:
        from generate import render_antigravity_manifest

        plugin = {
            "name": "compose-preview",
            "version": "0.14.0",
            "description": "Preview plugin.",
            "interface": {"displayName": "Compose Preview", "defaultPrompt": ["Render a preview."]},
            "assets": ["compose-preview-logo.png"],
        }
        manifest = render_antigravity_manifest(
            plugin=plugin,
            owner="Yuri Schimke",
            repository="https://github.com/yschimke/compose-agent-plugins",
            license_name="Apache-2.0",
        )
        self.assertEqual(manifest.get("logo"), "assets/compose-preview-logo.png")

    def test_mcp_eager_tools_only_for_antigravity(self) -> None:
        from generate import render_mcp_servers

        entries = [
            {
                "name": "compose-preview-mcp",
                "kind": "stdio",
                "command": "compose-preview",
                "args": ["mcp", "serve"],
                "eagerTools": ["render_preview"],
            }
        ]
        agy = render_mcp_servers("compose-preview", entries, "antigravity")
        self.assertEqual(agy["compose-preview-mcp"].get("tools"), {"render_preview": {"eager": True}})
        claude = render_mcp_servers("compose-preview", entries, "claude")
        self.assertNotIn("tools", claude["compose-preview-mcp"])

    def test_compose_preview_registers_simulator_open_eager_tool(self) -> None:
        mcp_config = json.loads(
            (ROOT / "plugins" / "compose-preview" / "mcp_config.json").read_text(encoding="utf-8")
        )
        cli_server = mcp_config["mcpServers"]["cli"]
        self.assertEqual(
            cli_server.get("tools"),
            {
                "render_preview": {"eager": True},
                "simulator_open": {"eager": True},
            },
        )

    def test_mcp_rejects_empty_eager_tools(self) -> None:
        from generate import render_mcp_servers

        entries = [
            {
                "name": "compose-preview-mcp",
                "kind": "stdio",
                "command": "compose-preview",
                "args": ["mcp", "serve"],
                "eagerTools": [],
            }
        ]
        with self.assertRaisesRegex(ValueError, "eagerTools"):
            render_mcp_servers("compose-preview", entries, "antigravity")

    def test_antigravity_hooks_preserve_timeout(self) -> None:
        from generate import render_antigravity_hooks

        rendered = render_antigravity_hooks(
            "compose-preview",
            [
                {"event": "SessionStart", "command": "scripts/session-start-summary.sh", "timeout": 10},
                {"event": "Stop", "command": "scripts/stop-gate.sh", "timeout": 360},
            ],
        )
        assert rendered is not None
        self.assertEqual(rendered["compose-preview"]["SessionStart"][0]["timeout"], 10)
        self.assertEqual(rendered["compose-preview"]["Stop"][0]["timeout"], 360)

    def test_antigravity_name_keeps_tool_names_within_64_chars(self) -> None:
        from generate import render_mcp_servers

        entries = [
            {
                "name": "compose-preview-mcp",
                "antigravityName": "cli",
                "kind": "stdio",
                "command": "compose-preview",
                "args": ["mcp", "serve"],
            }
        ]
        agy = render_mcp_servers("compose-preview", entries, "antigravity")
        self.assertIn("cli", agy)
        self.assertNotIn("compose-preview-mcp", agy)
        claude = render_mcp_servers("compose-preview", entries, "claude")
        self.assertIn("compose-preview-mcp", claude)

        # Antigravity namespaces plugin MCP tools as mcp_<plugin>_<server>_<tool> (<= 64 chars).
        longest_tool = "android_simulator_watchface_snapshot"
        full_name = f"mcp_compose-preview_cli_{longest_tool}"
        self.assertLessEqual(len(full_name), 64)

    def test_compose_render_excludes_duplicate_simulator_entrypoints(self) -> None:
        sidecar = json.loads(
            (ROOT / "plugins" / "compose-render" / "sidecars" / "compose-render" / "sidecar.json")
            .read_text(encoding="utf-8")
        )
        views = sidecar["ui_config"]["views"]
        self.assertEqual([view["path"] for view in views], ["/"])
        self.assertEqual([view["title"] for view in views], ["Compose Preview"])
        self.assertFalse((ROOT / "plugins" / "compose-render" / "sidecars" / "compose-preview").exists())

        mcp_config = json.loads(
            (ROOT / "plugins" / "compose-render" / "mcp_config.json").read_text(encoding="utf-8")
        )
        cli_server = mcp_config["mcpServers"]["cli"]
        self.assertEqual(
            cli_server.get("env"),
            {"COMPOSE_PREVIEW_MCP_EXCLUDE_TOOL_PREFIXES": "simulator_,android_simulator_"},
        )


if __name__ == "__main__":
    unittest.main()
