"""Check the signed release and reconstruct each decision independently of build.py."""
import base64
import hashlib
import json
import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

from cryptography.hazmat.primitives.serialization import load_pem_public_key

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from measurement_db.scripts.build_measurement_tables import validate_benchmark_datasets as shared

DIRECTORY = Path(__file__).resolve().parents[2] / "benchmarks" / "workgrade_records"
KEY_HASH = "d6e0a11b5a27bf0a3cad3b8fddf4ca3724785b528f224804ec0d88aa4a1105d0"


def digest(value):
    return hashlib.sha256(value).hexdigest()


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("a JSON key occurred twice")
    return dict(pairs)


def parse_answer(answer, jobs):
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", answer.strip(), re.I | re.S)
    try:
        obj = json.loads(fence[1] if fence else answer, object_pairs_hook=unique_keys)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) and obj.keys() <= jobs else None


class ReleaseTests(shared.DatasetTests):
    directory = DIRECTORY

    def test_signed_snapshot_and_each_decision(self):
        raw = self.directory / "raw"
        pem = (raw / "public-key.pem").read_bytes()
        receipt = json.loads((raw / "research-receipt.json").read_bytes())
        payload = receipt["payload"]
        self.assertEqual(digest(pem), KEY_HASH)
        self.assertEqual(payload["public_key_fingerprint_sha256"], KEY_HASH)
        self.assertEqual(receipt["signing_algorithm"], "Ed25519")
        message = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        load_pem_public_key(pem).verify(base64.b64decode(receipt["signature_base64"]), message)
        study = (raw / "context-study.json").read_bytes()
        self.assertEqual(digest(study), payload["study_sha256"])
        data = json.loads(study)
        jobs = {job["skill"]: job for job in data["tasks"]}
        models = {model["id"]: model for model in data["models"]}
        subjects = {s.display_name: s for s in self.tables["subjects"].itertuples()}
        items = {row.raw_item_id: row for row in self.tables["items"].itertuples()}
        self.assertEqual(set(models), set(subjects))
        self.assertEqual(len(items), len(self.tables["items"]))
        self.assertEqual(len(subjects), len(self.tables["subjects"]))
        answers = {(r.subject_id, r.item_id, r.trial): r
                   for r in self.tables["responses"].itertuples()}
        self.assertEqual(len(answers), len(self.tables["responses"]))
        traces = {t.response_id: t for t in self.tables["traces"].itertuples()}
        self.assertEqual(len(traces), len(self.tables["traces"]))
        repeated = defaultdict(list)
        cells, prompts, item_keys = set(), {}, set()
        returned = missing = decisions = exact = invalid = 0
        for c in data["calls"]:
            model, slot = c["model"], c["variant"]
            self.assertNotIn((model, slot), cells)
            cells.add((model, slot))
            condition, trial = {"repeat2": ("history", 2), "repeat3": ("history", 3)}.get(
                slot, (slot, 1)
            )
            prompt = data["prompts"][c["prompt_sha256"]]
            self.assertEqual(digest(prompt.encode()), c["prompt_sha256"])
            self.assertEqual(prompts.setdefault(condition, prompt), prompt)
            if c.get("answer") is None:
                self.assertIsNone(c["grades"])
                missing += 1
                continue
            returned += 1
            subject = subjects[model]
            self.assertEqual(str(subject.access_date), c["attempts"][-1]["started_at"][:10])
            self.assertEqual(subject.reasoning_effort, c["effort"])
            for name, feature in (("route", models[model]["route"]),
                                  ("weights", models[model]["weights"]),
                                  ("reported_model", c["reported"])):
                if feature is not None:
                    self.assertIn(f"{name}={feature}", subject.subject_features_extra)
            self.assertEqual(digest(c["answer"].encode()), c["answer_sha256"])
            parsed = parse_answer(c["answer"], jobs.keys())
            outcomes = {}
            self.assertCountEqual((g["skill"] for g in c["grades"]), jobs)
            for grade in c["grades"]:
                skill = grade["skill"]
                item_key = f"{condition}/{skill}"
                item = items[item_key]
                item_keys.add(item_key)
                ref = jobs[skill]["versions"][condition]["expected"]
                criterion = json.loads(item.grading_criterion)
                self.assertEqual(item.content, prompt)
                self.assertEqual(json.loads(criterion["reference_answer"]), ref)
                self.assertIn(f"Grade job {skill}.", criterion["rule"])
                self.assertIn(f"record_condition={condition}", item.item_features)
                self.assertIn(f"work_order={skill}", item.item_features)
                value = parsed.get(skill) if parsed else None
                valid = (isinstance(value, list) and len(value) == 3
                         and isinstance(value[0], str) and isinstance(value[2], str)
                         and (value[1] is None or (
                             type(value[1]) in (int, float)
                             and abs(value[1]) < 2**53 and int(value[1]) == value[1]
                         )))
                self.assertEqual(value, grade["value"])
                self.assertEqual(not valid, grade["format_error"] is not None)
                checks = [valid and value[i] == expected for i, expected in enumerate(ref)]
                self.assertEqual(checks, [grade[k] for k in ("source", "amount", "action")])
                passed = all(checks)
                self.assertIs(grade["passed"], passed)
                key = (subject.subject_id, item.item_id, trial)
                response = answers.pop(key)
                self.assertEqual(response.response, float(passed))
                trace = traces.pop(response.response_id)
                self.assertEqual((trace.subject_id, trace.item_id, trace.trial), key)
                self.assertEqual(trace.trace, c["answer"])
                outcomes[skill] = passed
                decisions += 1
                exact += int(passed)
                invalid += int(not valid)
            if condition == "history":
                repeated[(model, c["effort"], c["prompt_sha256"])].append(outcomes)
        self.assertFalse(answers)
        self.assertFalse(traces)
        self.assertEqual(item_keys, set(items))
        self.assertEqual(cells, {(model, slot) for model in models for slot in data["conditions"]})
        self.assertEqual(len(set(prompts.values())), len(prompts))
        counts = {"planned": len(cells), "returned": returned, "missing": missing,
                  "decisions": decisions, "exact": exact, "format_errors": invalid}
        for key, n in counts.items():
            self.assertEqual(data["totals"][key], n)
        triples = [runs for runs in repeated.values() if len(runs) == 3]
        counts.update(
            complete_triples=len(triples),
            changed_scores=sum(len({sum(r.values()) for r in runs}) > 1 for runs in triples),
            changed_decisions=sum(len({r[k] for r in runs}) > 1 for runs in triples for k in jobs),
        )
        shared.check_source_claims(self.expected, counts)


if __name__ == "__main__":
    unittest.main()
