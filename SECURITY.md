<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Pie Laboratories LLC -->

# Security

## Reporting a vulnerability

Please report it privately, through GitHub: on this repository's **Security** tab, choose **Report a vulnerability**.
Don't open a public issue for it.

That covers:

* the game as released here: a crash or worse from a file it loads, a save, a modified Lua script, anything it does
  that it shouldn't;
* this repository's build: its workflows, scripts, and how it reads the private sources and the game's assets;
* a release that doesn't match what this repository's workflow built (its checksum, or its build attestation).

A vulnerability in one of the game's third-party libraries is best reported to that library's own project.  This
repository lists them, with their known vulnerabilities, on each run of the **Known vulnerabilities** workflow; if one
of them affects the game and isn't listed, please say so here as well.

I'll acknowledge a report within a week and keep you posted on what's done about it.  _Over 'n' Under_ is made by one
person, so please be patient; a fix ships as a new release.

## Supported versions

Only the latest release.
