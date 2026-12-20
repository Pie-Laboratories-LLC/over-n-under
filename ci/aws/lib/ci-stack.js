// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Pie Laboratories LLC
import { CfnOutput, Duration, RemovalPolicy, Stack, Validations } from 'aws-cdk-lib';
import { BlockPublicAccess, Bucket, BucketEncryption } from 'aws-cdk-lib/aws-s3';
import { ManagedPolicy, OidcProviderNative, PolicyStatement, Role, WebIdentityPrincipal } from 'aws-cdk-lib/aws-iam';

const OIDC = 'token.actions.githubusercontent.com';

// The game's assets (Kenney's kits, the figures, the fonts -- not in git) and the role the CI's workflows take to read
// them, through GitHub's OIDC: a run trades its short-lived GitHub token for the role's credentials, so no AWS key is
// stored on GitHub.
//
// The role trusts only `repository` (as its tokens' subject names it), on `refs` -- the workflows run only on main (by hand) and v* tags, never on a pull
// request -- and may only list the bucket and read its objects. The game's private repository uploads to the bucket
// (its outils/publier-assets.sh) with the maintainer's own credentials.
//
// Checked by cdk-nag against NIST 800-53 rev 5 (bin/app.js): what it asks that the stack doesn't do is acknowledged
// below, with the reason.
//
// GitHub's OIDC provider is one per account: created here. If another project in the account needs it, it takes this
// one (OidcProviderNative.fromOidcProviderArn, the ARN in this stack's outputs) rather than making a second.
export class CiStack extends Stack {
  constructor(scope, id, props) {
    super(scope, id, props);
    const { repository, refs } = props;

    // the assets' access logs: who read or wrote what, kept a year. S3 writes them only to a bucket encrypted with its
    // own keys (SSE-S3), not KMS
    const logs = new Bucket(this, 'AccessLogs', {
      bucketName: 'pie-laboratories-over-n-under-assets-logs',
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      versioned: true,
      lifecycleRules: [{ expiration: Duration.days(365), noncurrentVersionExpiration: Duration.days(30) }],
      removalPolicy: RemovalPolicy.RETAIN,
    });
    Validations.of(logs).acknowledge(
      { id: 'NIST.800.53.R5-S3BucketLoggingEnabled', reason: 'the access-log bucket itself: logging it would log the logs' },
      { id: 'NIST.800.53.R5-S3DefaultEncryptionKMS', reason: 'S3 delivers server access logs only to SSE-S3 buckets' },
      { id: 'NIST.800.53.R5-S3BucketReplicationEnabled', reason: 'logs of a CI bucket: a second region is not worth it' },
    );

    // private, versioned (an asset replaced or deleted can be brought back), encrypted with KMS (AWS's own aws/s3 key:
    // free, and a bucket key keeps its requests few), HTTPS only, every access logged; kept if the stack is ever
    // destroyed -- the assets outlive their CI
    const bucket = new Bucket(this, 'Assets', {
      bucketName: 'pie-laboratories-over-n-under-assets',
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.KMS_MANAGED,
      bucketKeyEnabled: true,
      enforceSSL: true,
      versioned: true,
      serverAccessLogsBucket: logs,
      serverAccessLogsPrefix: 'assets/',
      // old versions are kept a while, not forever
      lifecycleRules: [{ noncurrentVersionExpiration: Duration.days(90) }],
      removalPolicy: RemovalPolicy.RETAIN,
    });
    Validations.of(bucket).acknowledge({
      id: 'NIST.800.53.R5-S3BucketReplicationEnabled',
      reason: "the assets' source is the maintainer's machine (re-uploadable any time) and the bucket is versioned; a "
        + 'second region would double the cost for nothing',
    });

    const github = new OidcProviderNative(this, 'GitHub', {
      url: `https://${OIDC}`,
      clientIds: ['sts.amazonaws.com'],
    });

    const role = new Role(this, 'ReadAssets', {
      roleName: 'over-n-under-ci-assets',
      description: "Over 'n' Under's public CI: reads the game's assets",
      maxSessionDuration: Duration.hours(1),
      assumedBy: new WebIdentityPrincipal(github.oidcProviderArn, {
        StringEquals: { [`${OIDC}:aud`]: 'sts.amazonaws.com' },
        StringLike: { [`${OIDC}:sub`]: refs.map((ref) => `repo:${repository}:ref:${ref}`) },
      }),
    });
    // just these two: not bucket.grantRead, which allows more of the bucket's metadata than the CI needs. A managed
    // policy, not inline (NIST: IAMNoInlinePolicy). The aws/s3 key needs no grant: it serves any principal of the
    // account reading through S3
    new ManagedPolicy(this, 'ReadAssetsPolicy', {
      managedPolicyName: 'over-n-under-ci-read-assets',
      description: "Over 'n' Under's public CI: list and read the game's assets",
      roles: [role],
      statements: [
        new PolicyStatement({ actions: ['s3:ListBucket'], resources: [bucket.bucketArn] }),
        new PolicyStatement({ actions: ['s3:GetObject'], resources: [bucket.arnForObjects('*')] }),
      ],
    });

    new CfnOutput(this, 'AssetsBucket', { value: bucket.bucketName });
    new CfnOutput(this, 'AccessLogsBucket', { value: logs.bucketName });
    new CfnOutput(this, 'GitHubOidcProviderArn', { value: github.oidcProviderArn });
    new CfnOutput(this, 'AssetsRoleArn', {
      value: role.roleArn,
      description: "the public repository's AWS_ASSETS_ROLE secret",
    });
  }
}
