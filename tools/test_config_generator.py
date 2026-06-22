#!/usr/bin/env python3
"""Focused validation for config_generator helper behavior."""

import unittest

from config_generator import (
    DEFAULT_CONFIG,
    SENSITIVE_KEYS,
    generate_config,
    mask_sensitive,
    merge_config,
    to_dotenv,
    to_json,
    to_k8s_configmap,
    to_toml,
    to_yaml,
)


class ConfigGeneratorTest(unittest.TestCase):
    def test_generate_config_applies_environment_overrides(self) -> None:
        development = generate_config("development")
        staging = generate_config("staging")
        production = generate_config("production")

        self.assertEqual(development["app"]["environment"], "development")
        self.assertTrue(development["app"]["debug"])
        self.assertEqual(development["database"]["name"], "tent_dev")
        self.assertEqual(development["market"]["rate_limit_per_second"], 1000)

        self.assertEqual(staging["app"]["environment"], "staging")
        self.assertTrue(staging["app"]["debug"])
        self.assertEqual(staging["database"]["name"], "tent_staging")
        self.assertEqual(staging["database"]["pool_max"], 20)
        self.assertEqual(staging["monitoring"]["tracing_sample_rate"], 0.5)

        self.assertEqual(production["app"]["environment"], "production")
        self.assertFalse(production["app"]["debug"])
        self.assertEqual(production["database"]["name"], "tent_production")
        self.assertEqual(production["database"]["pool_min"], 10)
        self.assertTrue(production["auth"]["mfa_required"])
        self.assertTrue(production["features"]["margin_trading"])

    def test_recursive_override_merge_preserves_nested_values(self) -> None:
        config = generate_config(
            "production",
            overrides={
                "database": {
                    "host": "db.internal",
                    "pool_max": 75,
                },
                "features": {
                    "dark_mode": False,
                },
            },
        )

        self.assertEqual(config["database"]["host"], "db.internal")
        self.assertEqual(config["database"]["pool_max"], 75)
        self.assertEqual(config["database"]["pool_min"], 10)
        self.assertEqual(config["database"]["ssl_mode"], DEFAULT_CONFIG["database"]["ssl_mode"])
        self.assertFalse(config["features"]["dark_mode"])
        self.assertTrue(config["features"]["margin_trading"])
        self.assertTrue(config["features"]["streaming"])

    def test_merge_config_does_not_mutate_base(self) -> None:
        base = {
            "database": {
                "host": "localhost",
                "pool": {"min": 2, "max": 10},
            },
            "auth": {"jwt_expiry_minutes": 60},
        }
        override = {"database": {"pool": {"max": 25}}}

        merged = merge_config(base, override)

        self.assertEqual(merged["database"]["host"], "localhost")
        self.assertEqual(merged["database"]["pool"], {"min": 2, "max": 25})
        self.assertEqual(base["database"]["pool"], {"min": 2, "max": 10})

    def test_mask_sensitive_redacts_nested_database_redis_and_jwt(self) -> None:
        config = generate_config(
            "production",
            overrides={
                "database": {"password": "database-secret"},
                "redis": {"password": "redis-secret"},
                "auth": {"jwt_secret": "jwt-secret"},
            },
        )

        masked = mask_sensitive(config)

        self.assertEqual(masked["database"]["password"], "***REDACTED***")
        self.assertEqual(masked["redis"]["password"], "***REDACTED***")
        self.assertEqual(masked["auth"]["jwt_secret"], "***REDACTED***")
        self.assertEqual(masked["database"]["host"], config["database"]["host"])
        self.assertEqual(masked["auth"]["jwt_expiry_minutes"], config["auth"]["jwt_expiry_minutes"])

    def test_sensitive_key_list_has_no_duplicates(self) -> None:
        self.assertEqual(len(SENSITIVE_KEYS), len(set(SENSITIVE_KEYS)))
        self.assertIn("database.password", SENSITIVE_KEYS)
        self.assertIn("redis.password", SENSITIVE_KEYS)
        self.assertIn("auth.jwt_secret", SENSITIVE_KEYS)

    def test_format_helpers_still_return_strings(self) -> None:
        config = mask_sensitive(generate_config("development"))

        self.assertIsInstance(to_json(config), str)
        self.assertIsInstance(to_dotenv(config), str)
        self.assertIsInstance(to_k8s_configmap(config), str)
        self.assertIsInstance(to_toml(config), str)
        self.assertIsInstance(to_yaml(config), str)


if __name__ == "__main__":
    unittest.main()
