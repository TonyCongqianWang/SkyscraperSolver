"""Status of kernel versions; with --fetch DIR, download their scratch/ logs,
summaries, winners and sidecars plus the notebook log into DIR/v<version>/.
The notebook is --kernel OWNER/SLUG, or the KAGGLE_KERNEL environment
variable (the one make_notebook.py wrote).

    python scripts/kaggle/status.py [--kernel OWNER/SLUG] 1035 1036 [--fetch scratch/kaggle]
"""
import argparse
import fnmatch
import os

from kaggle import api
from skyscraper_tools.tuning.fetch_kaggle_runs import (download_file, list_version_output_files,
                                                       parse_kernel_arg)

WANTED = ("*scratch/*.log", "*scratch/*summary*.json", "*scratch/*winners*.txt",
          "*scratch/*winners*.json", "*scratch/work_calibration*.model.json", "*scratch/work_calibration*.heldout.jsonl.gz",
          "*scratch/work_calibration*.micro.json", "*scratch/work_calibration*.collinearity.json",
          "*scratch/work_calibration*.build.json", "*.log")


def status(owner, slug, version):
    api.authenticate()
    with api.build_kaggle_client() as client:
        method = client.kernels.kernels_api_client.get_kernel_session_status
        req = method.__annotations__["request"]()
        req.user_name, req.kernel_slug, req.version_label = owner, slug, f"v{version}"
        resp = method(req)
        return str(resp.status), resp.failure_message


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("versions", type=int, nargs="+")
    parser.add_argument("--kernel", default=os.environ.get("KAGGLE_KERNEL"),
                        help="Notebook OWNER/SLUG (default: $KAGGLE_KERNEL; one is required)")
    parser.add_argument("--fetch")
    args = parser.parse_args()
    if not args.kernel:
        parser.error("name the notebook with --kernel OWNER/SLUG or KAGGLE_KERNEL")
    try:
        owner, slug = parse_kernel_arg(args.kernel)
    except ValueError as error:
        parser.error(str(error))
    for version in args.versions:
        state, failure = status(owner, slug, version)
        print(f"v{version}: {state}{' ' + failure if failure else ''}", flush=True)
        if not args.fetch or "COMPLETE" not in state and "ERROR" not in state and "CANCEL" not in state:
            continue
        for item in list_version_output_files(owner, slug, version):
            name = item.file_name
            if "/" in name and not name.split("/", 1)[1].startswith("scratch/") and not name.endswith(".log"):
                continue
            if any(fnmatch.fnmatch(name, pattern) for pattern in WANTED) and "/obj/" not in name:
                target = os.path.join(args.fetch, f"v{version}", name.replace("/", "__"))
                download_file(item.url, target)
                print("  fetched", name, flush=True)


if __name__ == "__main__":
    main()
