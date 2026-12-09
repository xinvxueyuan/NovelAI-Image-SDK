"""Validate a formal release against the full checkout fetched by Actions."""
import re
import subprocess
import sys


def commit(ref):
    return subprocess.check_output(["git", "rev-parse", "--verify", ref + "^{commit}"],
                                   text=True).strip()


def verify(version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)*", version):
        raise ValueError("invalid release version")
    tag = commit("refs/tags/v" + version)
    if tag != commit("HEAD"):
        raise ValueError(f"checked-out source is not v{version}")
    subprocess.run(["git", "merge-base", "--is-ancestor", tag,
                    "refs/remotes/origin/main"], check=True)


if __name__ == "__main__":
    verify(sys.argv[1])
