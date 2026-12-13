"""Workgrade's 15 decisions per call. Keep repeats as trials and retain shared context."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from measurement_db.build_base import BenchmarkBuild, ExactMatcher

# These are provider labels, not the chronological order of inference.
REPEATS = {"history": 1, "repeat2": 2, "repeat3": 3}


class WorkgradeRecords(BenchmarkBuild):
    def download(self):
        return self.fetch_sources("study")

    def build_subject_item_response_rows(self):
        data = json.loads((self.raw_dir / "context-study.json").read_text(encoding="utf-8"))
        if data["schema_version"] != "workgrade-context-study/v1":
            raise ValueError("Unexpected Workgrade study revision")
        models = {row["id"]: row for row in data["models"]}
        tasks = {row["skill"]: row for row in data["tasks"]}
        items, subjects = {}, {}
        verifier = ExactMatcher(spec=self.grading["verifiers"]["exact"]["spec"])
        for call in data["calls"]:
            if call["grades"] is None:
                # No returned model answer, so no item-level observations.
                continue
            label = call["model"]
            model = models[label]
            if label not in subjects:
                features = {
                    "reasoning_effort": call["effort"],
                    "route": model["route"],
                    "weights": model["weights"],
                    "reported_model": call["reported"],
                }
                subjects[label] = self.add_subject(
                    label,
                    features={k: v for k, v in features.items() if v is not None},
                    access_date=call["attempts"][-1]["started_at"][:10],
                )
            variant = call["variant"]
            version = "history" if variant in REPEATS else variant
            prompt = data["prompts"][call["prompt_sha256"]]
            for grade in call["grades"]:
                skill = grade["skill"]
                job = tasks[skill]
                key = f"{version}/{skill}"
                if key not in items:
                    expected = job["versions"][version]["expected"]
                    items[key] = self.add_item(
                        raw_item_id=key,
                        content=prompt,
                        features={
                            "work_order": skill,
                            "industry": job["industry"],
                            "record_condition": version,
                            "prompt_sha256": call["prompt_sha256"],
                        },
                        grading_criterion={
                            "rule": f"Grade job {skill}. " + self.grading["rule"],
                            "reference_answer": json.dumps(expected, separators=(",", ":")),
                        },
                        verifier=verifier,
                    )
                # An invalid returned JSON document is a scored failure for every
                # job. Reuse the complete original answer for each linked decision.
                self.add_response(
                    subject_id=subjects[label],
                    item_id=items[key],
                    trial=REPEATS.get(variant, 1),
                    response=float(grade["passed"]),
                    trace=call["answer"],
                )


if __name__ == "__main__":
    WorkgradeRecords(__file__).main_from_args()
