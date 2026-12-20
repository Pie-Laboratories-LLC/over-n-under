#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pie Laboratories LLC
"""The game's third-party code, and its known vulnerabilities.

    sbom.py <c-libraries checkout> <out.cdx.json> <out.md>

Everything third-party the game builds comes from c-libraries' third-party/: pinned git submodules, built from source
(and Lua, a release tarball). This lists them as a CycloneDX SBOM -- each with its repository, its pinned commit and
the release tag at that commit, if any -- and asks OSV (osv.dev) about each commit: OSV maps a commit to the
vulnerabilities whose affected ranges contain it. The report is Markdown, for the release page and the job summary.

Only the submodules' commits are read (git ls-tree), never their contents: no submodule needs checking out.
"""

import configparser
import json
import subprocess
import sys
import urllib.request
import uuid

# built by c-libraries, but not in anything the game ships -- checked with nm on the libraries the game links (curl:
# none of its code; OpenSSL: only libcrypto, inside libcore). Listed in the SBOM, reported apart, not counted
NOT_SHIPPED = {
    "Catch2": "the unit tests' framework",
    "gmp": "unit tests only",
    "curl": "built, but linked into nothing the game ships",
}

# what we know about a library's open vulnerabilities, shown beside them in the report
NOTES = {
    "cgltf": "no fixed release yet (the CVEs read \"through 1.15\", its latest); it parses only the game's own bundled models, "
             "never a file from a player or the internet",
}

OSV_BATCH = "https://api.osv.dev/v1/querybatch"
OSV_VULN = "https://api.osv.dev/v1/vulns/"


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def submodules(depot):
    """(path, url, commit) for each submodule under third-party/."""
    gitmodules = configparser.ConfigParser()
    gitmodules.read_string(git("show", "HEAD:.gitmodules", cwd=depot))
    urls = {gitmodules[s]["path"]: gitmodules[s]["url"] for s in gitmodules.sections()}
    found = []
    for line in git("ls-tree", "HEAD", "third-party/", cwd=depot).splitlines():
        mode, kind, sha, path = line.split(maxsplit=3)
        if kind == "commit" and path in urls:
            url = urls[path].replace("git@github.com:", "https://github.com/")
            found.append((path, url, sha))
    return found


def tag_at(url, sha):
    """The release tag at this commit, if the repository has one there (peeled tags first)."""
    try:
        out = subprocess.run(["git", "ls-remote", "--tags", url], check=True, capture_output=True, text=True,
                             timeout=60).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    tags = []
    for line in out.splitlines():
        commit, ref = line.split("\t")
        if commit == sha:
            tags.append(ref.removeprefix("refs/tags/").removesuffix("^{}"))
    return sorted(tags, key=len)[0] if tags else None


def post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def main():
    depot, out_sbom, out_report = sys.argv[1:4]
    head = git("rev-parse", "HEAD", cwd=depot).strip()
    components = []
    for path, url, sha in submodules(depot):
        name = path.removeprefix("third-party/")
        tag = tag_at(url, sha)
        owner_repo = url.removeprefix("https://github.com/").removesuffix(".git")
        components.append({
            "type": "library",
            "name": name,
            "version": tag or sha[:12],
            "purl": f"pkg:github/{owner_repo}@{tag or sha}",
            "externalReferences": [{"type": "vcs", "url": url}],
            "properties": [{"name": "git:commit", "value": sha}],
        })
    # Lua: a release tarball, not a submodule -- listed, but OSV can't place it by commit
    lua = [p for p in git("ls-tree", "--name-only", "HEAD", "third-party/", cwd=depot).splitlines()
           if p.startswith("third-party/lua-")]
    for p in lua:
        version = p.removeprefix("third-party/lua-")
        components.append({"type": "library", "name": "lua", "version": version,
                           "purl": f"pkg:generic/lua@{version}",
                           "externalReferences": [{"type": "distribution", "url": f"https://www.lua.org/ftp/lua-{version}.tar.gz"}]})
    # its serial number: a UUID named after c-libraries' commit -- the same code, the same SBOM (and attestation tools want
    # one: actions/attest rejects a CycloneDX document without it)
    serial = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'https://github.com/kazaak/c-libraries/commit/{head}')}"
    sbom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": serial, "version": 1,
            "metadata": {"component": {"type": "application", "name": "Over 'n' Under (third-party code)",
                                       "properties": [{"name": "c-libraries:commit", "value": head}]}},
            "components": components}
    with open(out_sbom, "w") as f:
        json.dump(sbom, f, indent=2)

    # OSV, by commit
    by_commit = [c for c in components if any(p["name"] == "git:commit" for p in c.get("properties", []))]
    queries = [{"commit": next(p["value"] for p in c["properties"] if p["name"] == "git:commit")} for c in by_commit]
    results = post(OSV_BATCH, {"queries": queries}).get("results", []) if queries else []
    # each vulnerability once: projects publish their own IDs beside the CVE (curl: CURL-CVE-... and CVE-...), and OSV
    # lists both -- merged by their aliases
    details = {}
    for r in results:
        for v in r.get("vulns", []):
            if v["id"] not in details:
                try:
                    details[v["id"]] = get(OSV_VULN + v["id"])
                except OSError:
                    details[v["id"]] = {"id": v["id"]}

    def merged(ids):
        groups = []
        for i in ids:
            names = {i, *details.get(i, {}).get("aliases", [])}
            for g in groups:
                if g & names:
                    g |= names
                    break
            else:
                groups.append(set(names))
        # the CVE first, if there is one
        return [sorted(g, key=lambda n: (not n.startswith("CVE-"), n)) for g in groups]

    lines = ["# Third-party code: known vulnerabilities", "",
             "Checked against [OSV](https://osv.dev) by each library's pinned commit.", "",
             "| Library | Version | Known vulnerabilities |", "|---|---|---|"]
    total, checked = 0, 0
    def cell(groups):
        return "none" if not groups else ", ".join(f"[{g[0]}](https://osv.dev/vulnerability/{g[0]})" for g in groups)
    for c, r in zip(by_commit, results):
        if c["name"] in NOT_SHIPPED:
            continue
        groups = merged([v["id"] for v in r.get("vulns", [])])
        total += len(groups)
        checked += 1
        note = f" -- {NOTES[c['name']]}" if groups and c["name"] in NOTES else ""
        lines.append(f"| {c['name']} | {c['version']} | {cell(groups)}{note} |")
    for c in components:
        if c not in by_commit:
            lines.append(f"| {c['name']} | {c['version']} | not checkable by commit (a release tarball) |")
    lines += ["", f"**{total} known vulnerabilities** in the {checked} libraries the game ships, checked by commit."]
    lines += ["", "## Built, but not in the game", "",
              "| Library | Version | Why | Known vulnerabilities |", "|---|---|---|---|"]
    for c, r in zip(by_commit, results):
        if c["name"] in NOT_SHIPPED:
            groups = merged([v["id"] for v in r.get("vulns", [])])
            lines.append(f"| {c['name']} | {c['version']} | {NOT_SHIPPED[c['name']]} | {len(groups) or 'none'} |")
    if total:
        lines += ["", "## Details", ""]
        for c, r in zip(by_commit, results):
            if c["name"] in NOT_SHIPPED:
                continue
            for g in merged([v["id"] for v in r.get("vulns", [])]):
                summary = next((details[n].get("summary", "") for n in g if n in details and details[n].get("summary")), "")
                lines.append(f"- **{c['name']}** [{g[0]}](https://osv.dev/vulnerability/{g[0]}): {summary}")
    with open(out_report, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{len(components)} components; {total} known vulnerabilities in what the game ships")


if __name__ == "__main__":
    main()
