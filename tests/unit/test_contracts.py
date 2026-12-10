import json
import unittest
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]


def read_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipeline = yaml.safe_load(
            (ROOT / "config/pipeline.yml").read_text(encoding="utf-8")
        )
        cls.schemas = {
            topic: read_json(path)
            for topic, path in cls.pipeline["kafka"]["topicos"].items()
        }
        cls.schemas["model-input"] = read_json(cls.pipeline["modelo"]["contrato_entrada"])
        cls.validators = {
            name: Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
            for name, schema in cls.schemas.items()
        }
        cls.cases = read_json("data/fixtures/casos-reportados.json")
        cls.climate = read_json("data/fixtures/clima.json")

    def test_schemas_and_fixtures(self):
        for name, schema in self.schemas.items():
            with self.subTest(schema=name):
                Draft202012Validator.check_schema(schema)
        self.assertCountEqual(
            [record["enfermedad"] for record in self.cases],
            self.pipeline["enfermedades"],
        )
        for topic, records in (("casos-reportados", self.cases), ("clima", self.climate)):
            self.assertEqual(len({record["event_id"] for record in records}), len(records))
            for record in records:
                with self.subTest(topic=topic, event_id=record["event_id"]):
                    self.assertIs(record["es_sintetico"], True)
                    self.validators[topic].validate(record)

    def test_cases_reject_bad_keys_counts_and_dates(self):
        validator = self.validators["casos-reportados"]
        record = self.cases[0]
        validator.validate(dict(record, casos_semana=None))
        validator.validate(dict(record, casos_semana=0))
        for change in (
            {"provincia_id": 9},
            {"semana_epi": 54},
            {"casos_semana": -1},
            {"disponible_desde": "2025-02-30T12:00:00Z"},
            {"disponible_desde": "2025-03-15T07:00:00-05:00"},
        ):
            with self.subTest(change=change):
                self.assertFalse(validator.is_valid(dict(record, **change)))

    def test_partial_climate_requires_matching_provenance(self):
        validator = self.validators["clima"]
        update = self.climate[1]
        validator.validate(dict(update, humedad_pct=None))
        self.assertFalse(validator.is_valid(dict(update, humedad_pct=101)))
        self.assertFalse(validator.is_valid(dict(update, lluvia_mm=0)))
        without_value = dict(update)
        del without_value["humedad_pct"]
        self.assertFalse(validator.is_valid(without_value))

    def test_alert_limits_match_pipeline(self):
        validator = self.validators["alertas-riesgo"]
        record = {
            "provincia_id": "09",
            "enfermedad": "dengue",
            "anio": 2025,
            "semana_epi": 10,
            "anio_objetivo": 2025,
            "semana_epi_objetivo": 12,
            "horizonte_semanas": 2,
            "probabilidad_brote": 0.72,
            "nivel_riesgo": "alto",
            "fecha_emision": "2025-03-15T12:00:00Z",
            "version_modelo": "fixture-v1",
            "event_id": "demo-alerta-09-dengue-2025-10-h2-fixture-v1",
            "es_sintetico": True,
        }
        validator.validate(record)
        self.assertEqual(
            self.schemas["alertas-riesgo"]["properties"]["horizonte_semanas"]["enum"],
            self.pipeline["horizontes_semanas"],
        )
        self.assertFalse(validator.is_valid(dict(record, horizonte_semanas=5)))
        self.assertFalse(validator.is_valid(dict(record, probabilidad_brote=1.01)))

    def test_feature_order_points_to_required_predictors(self):
        schema = self.schemas["model-input"]
        order = schema["x-feature-order"]
        self.assertEqual(len(order), len(set(order)))
        record = dict.fromkeys(order)
        record.update(
            provincia_id="09",
            anio=2025,
            semana_epi=10,
            enfermedad="dengue",
            fecha_emision="2025-03-15T12:00:00Z",
            es_sintetico=True,
            calidad_datos={"cobertura_sar_pct": None},
        )
        self.validators["model-input"].validate(record)
        self.assertFalse(self.validators["model-input"].is_valid(dict(record, casos_lag_1=1.5)))
        for name in order:
            with self.subTest(feature=name):
                self.assertIn(name, schema["required"])

    def test_source_paths_and_mode_roots(self):
        sources = yaml.safe_load((ROOT / "config/sources.yml").read_text(encoding="utf-8"))
        paths = [source["ruta_raw"] for source in sources["fuentes"].values()]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertTrue(all(not path.startswith("/") for path in paths))
        roots = self.pipeline["hdfs"]["raices"]
        self.assertEqual(set(roots["real"]), set(roots["demo"]))
        self.assertEqual(
            roots["demo"], {name: f"/demo{path}" for name, path in roots["real"].items()}
        )


if __name__ == "__main__":
    unittest.main()
