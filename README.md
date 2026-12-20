![Over 'n' Under](./docs/OverNUnder%20Title.png)

[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Pie-Laboratories-LLC/over-n-under/badge)](https://scorecard.dev/viewer/?uri=github.com/Pie-Laboratories-LLC/over-n-under)

# Introduction

This is the public repository for _Over 'n' Under_.  It isn't the game's source code, which is private, but the code
that builds it: _GitHub_ is, in effect, the game's build system.

The build is public for two reasons:

1. _GitHub_ hosts the releases.  Each download comes with its checksum and a build attestation, which proves the file
   is the one this workflow produced, not one built on my machine.
2. Nothing here guarantees I didn't, intentionally or otherwise, ship something malicious, but a public build should
   inspire some confidence.  In particular, anyone can see the third-party libraries the game uses, and which known
   vulnerabilities (CVEs) affect them.

# The pieces

* `c-libraries` - a collection of reusable libraries written in c++; these include support for vulkan, user interface, etc..
* `3rd party libraries` - these include `curl`, `openssl`, `libpng` and so forth.  These are libraries developed by 3rd parties that _Over 'n' Under_ uses.
* `Over 'n' Under` - the application code itself

# The build

The game is written in C++.  On _GitHub_, each build:

* lists the third-party libraries the game uses as a software bill of materials (SBOM), and checks them against
  [OSV](https://osv.dev) for known vulnerabilities; the check also runs weekly, since new ones are published after a
  release;
* builds the release, hardened (stack protector, fortified calls, bounds-checked containers), and reports the
  hardening on the run's summary;
* runs the unit tests, then again under AddressSanitizer and UndefinedBehaviorSanitizer;
* downloads the game's assets from AWS S3;
* packages the game for its platform.

Locally, I also analyse the code with clang-tidy, including clang's static analyser.  That stays off _GitHub_
because its findings quote the private source.
