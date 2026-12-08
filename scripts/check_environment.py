import argparse
import importlib
import importlib.metadata
import json
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["core", "train"], default="core")
    parser.add_argument("--output", default="results/environment_report.json")
    args = parser.parse_args()
    if args.profile == "train":
        os.environ["TF_USE_LEGACY_KERAS"] = "1"
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    packages = {
        "numpy": "numpy",
        "pandas": "pandas",
        "scipy": "scipy",
        "streamlit": "streamlit",
        "plotly": "plotly",
    }
    if args.profile == "train":
        packages.update({
            "tensorflow": "tensorflow",
            "tensorflow_recommenders": "tensorflow-recommenders",
            "keras": "keras",
            "tf_keras": "tf-keras",
            "pytest": "pytest",
        })
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "profile": args.profile,
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "python_target_met": sys.version_info[:2] == (3, 11),
        "packages": {},
        "training_smoke_test": "NOT_RUN",
        "export_parity_test": "NOT_RUN",
        "phase_0_complete": False,
    }
    for module, distribution in packages.items():
        try:
            importlib.import_module(module)
            report["packages"][module] = {
                "status": "PASS",
                "version": importlib.metadata.version(distribution),
            }
        except Exception as exc:
            report["packages"][module] = {
                "status": "FAIL",
                "error": f"{type(exc).__name__}: {exc}",
            }
    passed = report["python_target_met"] and all(
        item["status"] == "PASS" for item in report["packages"].values()
    )
    report["import_check"] = "PASS" if passed else "FAIL"
    output = Path(args.output)
    if not output.is_absolute():
        output = Path(__file__).resolve().parents[1] / output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
