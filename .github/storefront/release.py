"""Promote just the opted-in Deployment. Never log API bodies or kubeconfig."""
import json
import os
import re
import subprocess
import sys
import time

NS = "aks-store-demo"
APP = "store-front"
PIN = "storefront.release/image"
REPO = "ghcr.io/lyantovski/aks-store-demo/store-front"
IMMUTABLE = r"ghcr\.io/(lyantovski|azure-samples)/aks-store-demo/store-front@sha256:[0-9a-f]{64}"
K = ["kubectl", "--namespace", NS, "--request-timeout=12s"]


def command(args):
    p = subprocess.run(args, capture_output=True, timeout=25)
    if p.returncode:
        raise RuntimeError(f"{args[0]} request failed")  # stderr may contain response data
    return p.stdout


def state():
    d = json.loads(command(K + ["get", "deployment", APP, "-o", "json"]))
    m = d["metadata"]
    containers = d["spec"]["template"]["spec"]["containers"]
    pin = m["annotations"].get(PIN, "")
    if not (m["namespace"] == NS and m["name"] == APP and
            m["annotations"].get("meta.helm.sh/release-name") == "store" and
            m["annotations"].get("meta.helm.sh/release-namespace") == NS and
            m["labels"].get("app.kubernetes.io/managed-by") == "Helm" and
            re.fullmatch(IMMUTABLE, pin) and len(containers) == 1 and
            containers[0]["name"] == APP and containers[0]["image"] == pin):
        raise RuntimeError("Deployment ownership, container or Helm pin mismatch")
    return d, pin


def change(d, old, new):
    fields = [("/metadata/annotations/storefront.release~1image", old),
              ("/spec/template/spec/containers/0/image", old)]
    ops = [{"op": "test", "path": "/metadata/resourceVersion",
            "value": d["metadata"]["resourceVersion"]}]
    ops += [{"op": "test", "path": key, "value": value} for key, value in fields]
    ops += [{"op": "replace", "path": key, "value": new} for key, _ in fields]
    command(K + ["patch", "deployment", APP, "--type=json", "-p", json.dumps(ops), "-o", "name"])


def healthy(uid, expected, version=None):
    deadline = time.monotonic() + 210
    while time.monotonic() < deadline:
        d, pin = state()
        if uid != d["metadata"]["uid"] or pin != expected:
            raise RuntimeError("Deployment changed during verification")
        n = d["spec"]["replicas"]
        s = d.get("status", {})
        if (n > 0 and s.get("observedGeneration") == d["metadata"]["generation"]
                and all(s.get(k) == n for k in ("updatedReplicas", "availableReplicas", "readyReplicas", "replicas"))):
            base = f"/api/v1/namespaces/{NS}/services/{APP}/proxy/"
            try:
                body = json.loads(command(K + ["get", "--raw", base + "health"]))
                page = command(K + ["get", "--raw", base])
                if (body.get("status") == "ok" and (version is None or body.get("version") == version)
                        and b'<div id="app">' in page):
                    return
            except (ValueError, RuntimeError):
                pass
        time.sleep(4)
    raise RuntimeError("Rollout or storefront health check timed out")


def promote():
    sha, digest = os.environ["GITHUB_SHA"], os.environ["DIGEST"]
    if not re.fullmatch("[0-9a-f]{40}", sha) or not re.fullmatch("sha256:[0-9a-f]{64}", digest):
        raise RuntimeError("Invalid release identity")
    new = REPO + "@" + digest
    d, old = state()
    uid = d["metadata"]["uid"]
    if new == old:
        healthy(uid, new, sha)
        return
    healthy(uid, old)
    d, pin = state()
    if pin != old or uid != d["metadata"]["uid"]:
        raise RuntimeError("Baseline changed")
    if command(["gh", "api", "repos/lyantovski/aks-store-demo/branches/main",
                "--jq", "select(.protected).commit.sha"]).decode().strip() != sha:
        raise RuntimeError("Superseded; no change")
    try:
        change(d, old, new)
        healthy(uid, new, sha)
    except Exception:
        # Also handle an ambiguous patch timeout. Never undo someone else's rollout.
        current, pin = state()
        if current["metadata"]["uid"] != uid or pin not in (old, new):
            raise RuntimeError("Conflicting change; operator inspection required") from None
        if pin == new:
            change(current, new, old)
            healthy(uid, old)
            print("Previous immutable pin restored and healthy", flush=True)
        raise
    print(f"Healthy: {sha} -> {digest}")


if __name__ == "__main__":
    try:
        promote()
    except Exception as exc:
        sys.exit(f"Storefront release failed ({type(exc).__name__}); inspect the deployment and its Helm pin.")
