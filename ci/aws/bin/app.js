#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pie Laboratories LLC
//
// The AWS side of the CI: one stack, OverNUnderCiStack (lib/ci-stack.js).
//
//   cd ci/aws && npm ci && npx cdk deploy     (with credentials that may create buckets and IAM roles)
//
// The account is whichever the credentials are for; the region is pinned, not left to AWS_REGION.
import { App, Validations } from 'aws-cdk-lib';
import { NIST80053R5Checks } from 'cdk-nag';
import { CiStack } from '../lib/ci-stack.js';

const env = { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'us-east-1' };

const app = new App();
new CiStack(app, 'OverNUnderCiStack', {
  env,
  description: "Over 'n' Under's public CI: the game's assets, and the role its workflows read them with",
  // the only repository whose workflows may read the assets, and the refs they run on. Its OIDC tokens use GitHub's
  // immutable subject: owner and repository by name and numeric ID -- a repository deleted and made again under the
  // same name has a new ID, and isn't trusted (gh api repos/<owner>/<repo>/actions/oidc/customization/sub)
  repository: 'Pie-Laboratories-LLC@315987538/over-n-under@1503605137',
  refs: ['refs/heads/main', 'refs/tags/v*'],
});

// cdk-nag, NIST 800-53 rev 5: every rule checked at synth, an error stops it; what the stack doesn't follow, it says why
// (Validations.of(...).acknowledge in lib/ci-stack.js)
Validations.of(app).addPlugins(new NIST80053R5Checks(app, { verbose: true }));
