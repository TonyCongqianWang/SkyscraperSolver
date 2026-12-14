"""Status of kernel versions; with --fetch DIR, download their scratch/ logs,
summaries, winners and sidecars plus the notebook log into DIR/v<version>/.

    python scripts/kaggle/status.py 1035 1036 [--fetch scripts/kaggle/out]
"""
import argparse
import fnmatch
import os

from kaggle import api
from skyscraper_tools.tuning.fetch_kaggle_runs import download_file, list_version_output_files

# The notebook's "owner/slug" (make_notebook.py writes to the same one).
OWNER, SLUG = os.environ.get("KAGGLE_KERNEL", "tony14587/spsa-tuning").split("/")
WANTED = ("*scratch/*.log", "*scratch/*summary*.json", "*scratch/*winners*.txt",
          "*scratch/*winners*.json", "*scratch/work_calibration*.model.json", "*scratch/work_calibration*.heldout.jsonl.gz",
          "*scratch/work_calibration*.micro.json", "*scratch/work_calibration*.collinearity.json",
          "*scratch/work_calibration*.build.json", "*.log")


def status(version):
    api.authenticate()
    with api.build_kaggle_client() as client:
        method = client.kernels.kernels_api_client.get_kernel_session_status
        req = method.__annotations__["request"]()
        req.user_name, req.kernel_slug, req.version_label = OWNER, SLUG, f"v{version}"
        resp = method(req)
        return str(resp.status), resp.failure_message


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("versions", type=int, nargs="+")
    parser.add_argument("--fetch")
    args = parser.parse_args()
    for version in args.versions:
        state, failure = status(version)
        print(f"v{version}: {state}{' ' + failure if failure else ''}", flush=True)
        if not args.fetch or "COMPLETE" not in state and "ERROR" not in state and "CANCEL" not in state:
            continue
        for item in list_version_output_files(OWNER, SLUG, version):
            name = item.file_name
            if "/" in name and not name.split("/", 1)[1].startswith("scratch/") and not name.endswith(".log"):
                continue
            if any(fnmatch.fnmatch(name, pattern) for pattern in WANTED) and "/obj/" not in name:
                target = os.path.join(args.fetch, f"v{version}", name.replace("/", "__"))
                download_file(item.url, target)
                print("  fetched", name, flush=True)


if __name__ == "__main__":
    main()
