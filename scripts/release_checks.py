"""Narrow release guard, not a comprehensive security scanner."""
from pathlib import PurePosixPath
import subprocess
import tomllib


def main():
    paths=subprocess.check_output(["git","ls-files","-z"]).decode().split("\0")
    bad=[]
    for path in filter(None,paths):
        p=PurePosixPath(path)
        if path.startswith(("data/raw/","data/processed/")) or p.name in (".env",".envrc","secrets.toml") or p.suffix.lower() in (".pem",".key",".pfx",".p12"):
            bad.append(path)
    if bad:
        raise RuntimeError("Prohibited tracked paths: "+", ".join(bad))
    with open(".streamlit/config.toml","rb") as f:
        c=tomllib.load(f)
    assert c["server"]["enableXsrfProtection"] and c["server"]["enableCORS"]
    assert c["browser"]["gatherUsageStats"] is False
    print("RELEASE_GUARD_PASS: tracked paths and configured browser/server protections",flush=True)


if __name__=="__main__":
    main()
