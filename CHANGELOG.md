# Changelog

All notable changes to this repo's contract bundle are documented here. The
version here is a **bundle tag** for this repo, independent of (but mapped
against) the three sub-contracts' own versions - see `README.md` "Tag scheme"
and `contracts/VERSIONING.md` for what each number means and how it moves.

## v2.0.0 (2026-12-13) - the contracts SessionLayer 1.0.0 ships with

The bundle the SessionLayer 1.0.0 components vendor: the Control Plane,
Gateway, Agent and Dashboard `1.0.0` all pin it in their `contracts.lock`. It
carries:

| Contract | Version | Where |
|---|---|---|
| REST API of the Control Plane | OpenAPI `info.version` `1.0.0`, URI major `/v1` | `contracts/openapi/openapi.yaml`; problem types in `openapi/problems.md` |
| Control Plane gRPC (Gateway; Agent enroll and renew) | protocol `1.1`, every peer advertising `[1.1, 1.1]`; `1.0` is retired | `contracts/proto/` |
| Agent↔Gateway wire protocol | `1.0` | `contracts/wire/agent-gateway-v1.md` |
| Recording container | SLREC2, with its conformance vectors | `contracts/recording/` |
| Audit actions | the closed list of `action` values | `contracts/audit/actions.md` |
| Gateway↔Gateway relay | EXPERIMENTAL, outside the compatibility promise | `contracts/wire/gateway-relay-v1.md` |

**No change against `v2.0.0-rc.3`.** Every OpenAPI, proto, wire, recording,
audit and conformance file is identical to the last release candidate.
`contracts/lint.sh` runs `buf breaking` against `v2.0.0-rc.3`; it moves to
`v2.0.0` once this tag exists, and stays on the latest release from then on.

**What changed since `v0.3.1`,** the last bundle before 1.0. The full list is in
the three release-candidate sections below:

- `v2.0.0-rc.1` is the contract freeze. The REST contract becomes OpenAPI
  `1.0.0`, and it is a breaking change for REST clients of `v0.3.1`, which is
  why the bundle is a MAJOR: REST mTLS and the REST device-flow endpoints are
  gone, the token endpoint follows RFC 6749 and serves RFC 8414 metadata, every
  error is an RFC 9457 problem document, service-account credentials expire by
  default, a `private_key_jwt` credential is a public key, and values and
  fields that nothing could produce or read are removed. The recording
  container SLREC2 is specified with conformance vectors, every peer
  negotiates its protocol version, gRPC `1.1` is the baseline, and every proto
  change is additive.
- `v2.0.0-rc.2` adds one response entry: back-channel logout lists the `404`
  it answers when OIDC sign-in is not configured.
- `v2.0.0-rc.3` carries no contract change.

**From this tag on,** the contracts change as `contracts/VERSIONING.md` says:
an addition is a MINOR bundle release, a breaking change needs the next MAJOR,
and anything removed or renamed is deprecated first and keeps working until
then. The OpenAPI breaking-change gate and `buf breaking` measure every change
against the latest release. Which component versions belong together, and for
how long each is supported, is in
[Compatibility and support](https://github.com/SessionLayer/Documentation/blob/main/docs/operations/compatibility.md).

`v2.0.0-alpha.14` was cut from an unmerged branch by mistake; do not vendor it.
None of the `v2.0.0-alpha.N` tags is a release.

## v2.0.0-rc.3 - the contract of rc.2, for the 1.0.0-rc.3 components

The third release candidate of the 2.0.0 bundle, and the bundle the 1.0.0-rc.3
components vendor. It carries no contract change: `contracts/` is identical to
`v2.0.0-rc.2` except for `contracts/lint.sh`. The Control Plane change rc.3
ships, refusing to start on a database that a newer release migrated, adds no
operation, response, message or field. No consumer has to change to take it.

`contracts/lint.sh` now runs `buf breaking` against `v2.0.0-rc.2` instead of
`v2.0.0-rc.1`. The baseline stays the latest release candidate until GA, then
moves to `v2.0.0`.

## v2.0.0-rc.2 - back-channel logout lists the `404` it answers without OIDC

The second release candidate of the 2.0.0 bundle, and the bundle the 1.0.0-rc.2
components vendor. It carries no contract change against `v2.0.0-rc.1` beyond
one additive response entry: no operation, schema, parameter, proto, wire
message or recording format changes, and every `.proto`, wire and SLREC2 file is
identical to `v2.0.0-rc.1`. No consumer has to change to take it.

**Back-channel logout lists its `404`.** `POST /v1/auth/backchannel-logout`
now lists `404`, a problem document, which the Control Plane answers whatever is
posted when OIDC sign-in is not configured, because there is no identity
provider to send a logout and no issuer to validate one against. The
`oidc-sign-in` tag already said that every route under it answers `404` then,
and the other three operations listed it. This one did not, because the Control
Plane 1.0.0-rc.1 still served the route without OIDC and answered `500`; from
1.0.0-rc.2 it answers the `404`. Additive, so no `BREAKING-CHANGES.md` row:
`scripts/openapi-breaking.py` reports no breaking change against `v2.0.0-rc.1`.

`contracts/lint.sh` now runs `buf breaking` against `v2.0.0-rc.1`, the contract
freeze, instead of `v0.3.1`. The baseline stays the latest release candidate
until GA, then moves to `v2.0.0`.

## v2.0.0-rc.1 - the REST contract becomes OpenAPI 1.0.0, the recording container is specified, and every peer negotiates

The first release candidate of the 2.0.0 bundle that ships with the 1.0
components, and the contract freeze (EC-6). From this tag on the OpenAPI
breaking-change gate measures every change against it, and `buf breaking` does
too once `contracts/lint.sh` moves its baseline here. A break after the freeze
needs a new release candidate. The `v2.0.0-alpha.N` tags before it were working
pins for the component repositories; none of them is a release.

`v2.0.0-alpha.14` was cut from an unmerged branch by mistake; do not vendor it.
`v2.0.0-alpha.15` supersedes it.

`info.version` moves from `0.1.0` to `1.0.0`: this is the REST contract the 1.0
components ship with. Before freezing it, this change takes out what could never
work, makes the token endpoint an OAuth endpoint that OAuth clients can talk to,
and puts a gate in front of every later break. Breaking for consumers, and the
reason the next bundle is a MAJOR (`v2.0.0`). The gRPC protocol stays `1.1`, the
wire protocol `1.0` and the URI major `v1`. Every proto change is additive.

**REST mTLS is gone.** No TLS listener ships and the load balancer terminates
TLS, so a client certificate never reached the Control Plane. The `mtls`
security scheme, `POST /v1/auth/device` and `POST /v1/auth/device/poll` (the
Gateway starts device flows over gRPC `OuterLegAuth`), and the `mtls`
service-account credential type and auth method are removed. The README states
how the HTTP Basic escape hatch is gated: off unless enabled, source-CIDR
allow-listed, warned about at startup, and never an API scheme.

**The token endpoint follows RFC 6749.** The body is form-encoded; unknown
parameters are ignored; `client_secret_basic` joins `client_secret_post` and
`private_key_jwt`; a `client_id` that names another client is `invalid_client`;
a `private_key_jwt` assertion's `aud` must be the issuer identifier and nothing
else (RFC 7523 as updated by RFC 10070); errors are the RFC 6749 §5.2 object
rather than a bare status; and a non-empty `scope` is `invalid_scope`, because
the server defines no scopes. `clientCredentials.tokenUrl` is now the real path,
`/v1/oauth2/token`, and `/.well-known/oauth-authorization-server` serves RFC 8414
metadata. Both need an `https` issuer identifier: a Control Plane without one
serves no metadata and refuses `private_key_jwt`.

**Every error is a problem document, with types a client can rely on.** `type`
is `about:blank` unless the status is ambiguous. The two custom types,
`validation-error` and `idempotency-key-conflict`, move from the placeholder
`docs.sessionlayer.example` to `https://sessionlayer.github.io/problems/<slug>`,
and `contracts/openapi/problems.md` catalogs them.

**Values that nothing could produce are removed.** `CaAlgorithm` loses `ed25519`,
`rsa-2048` and `rsa-4096`, which no backend signs; `RecordingKeySealAlgorithm`
loses `rsa_oaep_sha256`, which the Gateway never implemented. Proto
`KEY_SEAL_ALGORITHM_RSA_OAEP_SHA256` stays declared, marked reserved, because
removing it would break `buf breaking`. `agent_forward` stays in `Capability`,
now described as reserved and always refused.

**Fields that were stored and never read are removed.**
`ServiceAccount.tokenTtlSeconds` goes: every machine token has the Control
Plane's token lifetime. A break-glass policy loses `alertTarget`,
`recordingStrict`, `reviewRequired` and `authPath`, because break-glass behaviour
is fixed, and with nothing left to change its `PUT` goes too.
`GatewayResource.joinMethod` narrows to `token`, the only Gateway enrollment
method. `ServiceAccount.keyReference` goes from the resource and from the create
and update requests: an operator's note the Control Plane never used to
authenticate (a client authenticates with one of the service account's
credentials). With it goes the only `422` those two operations could answer;
`BREAKING-CHANGES.md` accepts the removal against `v2.0.0-alpha.13`.

**Service-account credentials expire by default.** A `client_secret` lives 90
days unless the request asks for less, and never more than 365. A
`private_key_jwt` credential lives 365 days by default; it is non-expiring only
with an explicit, audited `nonExpiring: true`.
`GET /v1/service-accounts/{id}/credentials` lists credentials, and
`expiringSoon` marks those with under 14 days left, so rotation by overlap can
be planned.

**A `private_key_jwt` credential is a public key.** The `jwksUri` request
property goes: the Control Plane stored the URI but never fetched a JWKS, so a
credential registered that way could never authenticate. `publicKeyPem` is
required for `private_key_jwt`; a key rotates by issuing a credential for the
new key and revoking the old one. Fetching a client's JWKS would add an outbound
fetch (TLS, size and time bounds, caching, address guards) to the token
endpoint; it can come back additively in 1.x. `BREAKING-CHANGES.md` accepts
the removal against `v2.0.0-alpha.9`.

**A recording can be checked against the Control Plane's record.**
`RecordingResource` gains `containerFormat` (`slrec2`), `kid`, `contentDigest`
and `objectVersionId`, and `status` becomes an enum. A reader with
`recording:replay` can now select the customer key and anchor a downloaded
SLREC2 object without audit access. The customer-key endpoint accepts only the
canonical key encoding, so a key's `fingerprintSha256` is the SLREC2 `kid`.

**The audit chain stops promising what Postgres cannot keep.** `seq` is
increasing but not gapless: a rolled-back transaction consumes a value without
writing a row, so the contract no longer says that a gap means a missing row.
Linkage is the check, and a verifier starts at the oldest retained row, not at
64 zeroes.

**The audit action list is part of the contract.** `contracts/audit/actions.md`
is the closed list of `action` values, including ten the Control Plane emitted
but the documentation never listed, the closed `sftp.*` family with
`sftp.audit_incomplete`, the reserved `audit.checkpoint`, and `recording.reap`,
written when the Control Plane fails a recording that no Gateway will finalize.

**The Control Plane recomputes its audit chain on request.**
`GET /v1/audit-chain/verification` recomputes each row's `recordHash` from its
content and checks the linkage and that `occurredAt` never decreases, at most
`maxRows` rows per call, and answers `AuditChainVerification`. It reports
whether the walk verified, how its start was anchored, whether it reached the
head, the first and last rows it walked, and on a break the row and the reason.
Every row is walked; a row without a hash is a failure. Without `fromSeq` the
oldest retained row must be the boundary the newest `audit.prune` row recorded,
or the first row ever written. With `fromSeq` and the `recordHash` recorded for
it, the walk starts at that checkpoint. A next page starts from the previous
page's head. One verification runs at a time on each replica, and a second is a
`429`. Gated on an unscoped `audit:read`, like the chain fields, and audited as
the new action `audit.verify`. The description says what the chain cannot show:
the hash is not keyed, so a holder of the runtime database credential can append
correctly chained rows, and events must be forwarded off the platform. Additive,
so no `BREAKING-CHANGES.md` row.

**Each audit prune is in the chain.** The new action `audit.prune` is written by
the database owner's prune function itself. It records the cutoff, the dropped
partitions and the oldest remaining row, the boundary a verification checks.

**A lock deny names its lock.** An `authz.decision` deny whose reason is
`LOCKED` carries the denying lock's id as `lock_id` in its detail, so the row
names the exact lock rather than "some lock", whichever operation created it.

**Breaking changes now need a reviewed acceptance.** `scripts/openapi-breaking.py`
diffs the spec against the last release tag with a pinned `oasdiff` and fails on
any break that `BREAKING-CHANGES.md` does not accept, or on an acceptance that
matches nothing. `VERSIONING.md` §5.1 writes down how `info.version` moves and
the `x-stability-level` marker for EXPERIMENTAL operations and properties.

**SSH authorization's group membership is visible.** The Control Plane now
matches the `groups` selectors of data-plane rules, locks and session-limit
policies against its own record of each identity's IdP groups, captured from
validated tokens at every OIDC sign-in it sees, and no longer reads the group
list a Gateway sends. That record decides real access, so an operator who sees a
group allow fail, or a group deny apply, needs to know what the Control Plane
believed and how old the belief is. `GET /v1/group-snapshots` lists the
snapshots, filterable by `identity` and by `state` (`fresh` or `stale`). Each
entry carries the groups, when the IdP asserted them (the token's `iat`), when
and through which sign-in path the Control Plane captured them, and the instant
the entry goes stale. It is read-only and gated on `rbac:read`, the permission
that reads the rules the snapshots feed. An identity with no snapshot has no
entry; the description states what unknown membership means for allows and for
denies. The audit action list gains `groups.snapshot.capture`. The proto comments
on `AuthorizeRequest.identity_groups` (ignored), `ResolvedIdentity.groups` (not
set) and `DecisionContext.identity_groups` (the Control Plane's last-known
groups) now say what the Control Plane does with them; no field, number or type
changed. All of this is additive, so it needs no `BREAKING-CHANGES.md` row.
The `groups.snapshot.capture` row also covers a sign-in whose groups could not
be captured (outcome `failure` or `denied`, which invalidates the identity's
snapshot), and the `authz.decision` and `breakglass.activation` rows list their
group-membership detail keys.

**Two descriptions now say what the Control Plane does.** `limit` is 1 to 200,
as its schema always said; a value outside that range is a `400`, not clamped
to the maximum as the description claimed. A group snapshot the Control Plane
invalidated (a later sign-in whose groups could not be captured) is `stale`, and
its `staleAt` is the invalidation when that came before the TTL expiry. Wording
only: no schema changed.

**Break-glass takes `sk-ssh-ed25519` keys and requires user verification.**
`POST /v1/breakglass/credentials` accepts an `sk-ssh-ed25519@openssh.com` key
besides `sk-ecdsa-sha2-nistp256@openssh.com`; any other type is a `400`, as
before. The Gateway now refuses a break-glass signature whose FIDO flags do not
assert both user presence and user verification, so a break-glass key must be
generated with `ssh-keygen -O verify-required` and without
`-O no-touch-required`. A key registered without user verification can no
longer authenticate break-glass: re-generate and re-register it before
upgrading. The `ResolveBreakglassKey` comment in `auth.proto` now says what the
Gateway checks before calling it, and no longer says that user presence goes
unchecked server-side. No field, type, number or bound changes, and the set of
accepted requests only grows, so `BREAKING-CHANGES.md` needs no row.

**A break-glass key used without its PIN or touch is audited and alerted on.**
`ResolveBreakglassKeyRequest` gains `optional uint32 sk_flags = 4`, the FIDO
flags of the client's verified signature. The Control Plane mints a break-glass
token only when the key is registered and `sk_flags` asserts both user presence
and user verification. A registered key presented without them is refused,
audited as `breakglass.resolve` `denied` with reason `user_verification_missing`
or `user_presence_missing`, and raises a security alert: it is what a stolen
authenticator looks like. The Gateway reports the flags, still asks the Control
Plane about a break-glass key whose flags it refuses, and refuses that login
itself whatever the answer. An unknown key gets the same generic refusal as
before, so nothing discloses which keys are registered. Additive on the wire,
but the Control Plane now refuses break-glass from a Gateway that does not send
`sk_flags`: upgrade Gateways before the Control Plane.

**Pins can be revoked by identity.** `DELETE /v1/pins?identity=` revokes every
live pin of one identity and answers with how many (`PinRevocation`):
offboarding is an admin revoke-by-identity, and until now it took one
`DELETE /v1/pins/{pinId}` per pin. Gated on `user:manage` and audited as
`pin.revoke`, like the single revoke. Additive, so no `BREAKING-CHANGES.md`
row. The description says that the batch is all or nothing and audited per pin,
that open sessions survive a revoke (offboard by locking first, then revoking),
and that a confusable spelling is refused.

**The OIDC sign-in endpoints are in the contract.** The Control Plane served
five routes the document did not describe: the device sign-in page and its form
(`GET`/`POST /v1/auth/verify`), the confirmation form
(`POST /v1/auth/verify/confirm`), the OIDC redirect URI (`GET /v1/auth/callback`)
and the OIDC Back-Channel Logout receiver (`POST /v1/auth/backchannel-logout`).
They are listed under the new `oidc-sign-in` tag, each with an explicit
`x-stability-level`: the verification page and the redirect URI, which people and
identity providers are given, are `stable`; the two forms, which only the
Control Plane's own pages post, and back-channel logout, experimental in 1.0, are
`alpha`. The pages answer with HTML, errors included, which the `Errors`
paragraph now names as its third exception (`HtmlPage` response). A generated
server gets an `OidcSignInApi` interface the Control Plane need not implement;
these routes stay hand-written. Additive, so no `BREAKING-CHANGES.md` row.

**The `vault` CA backend is described as the signer it is.** `CaBackend` no
longer calls `vault` an integration seam with no implementation: it names the
HashiCorp Vault and OpenBao SSH secrets engine, the public-key-only
`POST /v1/<mount>/sign/<role>` (never `/issue`), the check of every returned
certificate against the CA key pinned at adoption, and the
`sessionlayer.ca.vault.*` configuration. `RotateCaRequest` documents the
`<mount>/roles/<role>` `keyReference`, adoption as read-only, the role checks
for the user-facing CA, and the `409` for a key service that cannot back the CA
or a key or Vault mount that is or was another CA kind's. Descriptions only: no
schema change, so no `BREAKING-CHANGES.md` row.

**CA rotation is staged.** `POST /v1/cas/{caId}/rotate` used to provision a key
and promote it in one step, so a new session-CA key signed certificates before
any node trusted it. It now stops at `incoming`. Two new operations finish the
job: `POST /v1/cas/{caId}/promote` makes the incoming CA active, and
`POST /v1/cas/{caId}/drain` retires the outgoing one. A drain waits until
certificates the outgoing key signed have expired - 5 minutes for the session
CA, the host-certificate lifetime for the host CA, each plus
`sessionlayer.ca.sign-timeout` for a signature still in flight - unless `force`
is set, which is for a key believed compromised. `GET /v1/cas/{caKind}/public-key` adds
`trusted`: every key the kind trusts, `incoming` and `outgoing` included, which
is what a node's `TrustedUserCAKeys` or a client's `@cert-authority` entries must
hold through a rotation. The audit catalog adds `ca.promote` and `ca.drain`, and
`ca.rotate` now means a rotation began. No change `oasdiff` reports as breaking,
but a client that expected `rotate` to promote must now call `promote`.

**Deleting a CA follows its rotation state.** `DELETE /v1/cas/{caId}` on an
`outgoing` CA is now a `409` that names `drainCa`: deleting it removed its key
from the trusted set at once, skipping the wait for its certificates to expire
that a drain enforces, and needed only `ca:manage`. Deleting an `incoming` CA
abandons the rotation and needs `ca:rotate`, the permission that began it.
Deleting the `active` CA stays refused; an `expired` CA is deleted as before.
`PUT /v1/cas/{caId}` is a `409` on any CA whose key is in the trusted set
(`incoming`, `active` or `outgoing`): rotation is the only way a trusted key
changes.
The `409` that refuses an early drain carries `drainableAt`, an RFC 9457
extension member, so a client can show when the drain is allowed without
parsing `detail`.

**A CA says when its key became trusted.** `CaResource` adds the read-only
`trustedSince`: when the CA's key entered its kind's trusted set, which is when
the CA was created. The Control Plane cannot see a fleet's trust files, so this
is the warning it can give: before promoting an incoming CA, compare its
`trustedSince` with how long the fleet takes to pick up a new trusted key. The
`ca.promote` audit detail records the same dwell as `incomingTrustedForSeconds`.

**A user CA can be an external CA the Control Plane only trusts (W-42).**
`CaBackend` gains `external`: the user CA's key belongs to a CA the Control
Plane never signs through, such as step-ca, or a Vault or OpenBao SSH engine
it holds no credentials for. `keyReference` is that CA's ECDSA public key as an
OpenSSH line, and the Control Plane trusts the certificates it signed for
user-certificate login. Each certificate's key id is mapped to an identity
through the Control Plane's `sessionlayer.ca.external.user-cert.key-id-pattern`,
and a user CA cannot move onto `external` until it is set. Only the `user` kind
can use it; `external` for the `session` or `host` CA is a `422`, and it is
never the default backend. A key that is or was another kind's is refused, as
for every backend. Adding the value to responses is accepted in
`BREAKING-CHANGES.md`; a client that switches over `CaBackend` needs a case for
it.

**Two more descriptions say what the Control Plane does.**
`AuditChainVerification.complete` is also false when a page stopped early at
its time budget, a share of the request deadline; such a page still walks at
least two rows, so the next page gets further. `GET /v1/healthz` is liveness
only: always `200` with `status: pass` while the Control Plane serves, with
readiness at `/actuator/health/readiness`. Its `503` response, which it never
answered, is removed. `oasdiff` reports that removal at INFO, not as a break,
so there is no `BREAKING-CHANGES.md` row. Otherwise wording only.

**The recording container is specified.** `contracts/recording/slrec-v2.md`
specifies SLREC2, the container in which the Gateway seals a session recording to
the customer-held key before the recording goes to WORM storage. The bundle has
not specified this format until now.

It is the longest-lived thing the platform writes: objects are read years after the
Gateway that wrote them has been replaced. The pre-1.0 format, SLREC1, was defined
only by its three implementations, and they disagree about which header bytes they
check. SLREC2 gets a new magic, so a 1.0 reader reports an SLREC1 object as
unsupported, not as tampered.

SLREC2 closes these defects of the pre-1.0 format:

- **Truncation.** Nothing marked the end of an SLREC1 object, so one cut at a frame
  boundary still decrypted cleanly. Every SLREC2 object now ends in one
  authenticated final frame. That frame carries the capture status, the plaintext
  length and the hash-chain head, and an object without it is reported as
  INCOMPLETE.
- **Write failures.** When a write failed, for example at the object-size cap, the
  SLREC1 writer had already used up a frame index. The next frame then landed out
  of sequence, and every reader rejects the recording at that frame. The SLREC2
  writer instead:
  - advances only over appends it has confirmed;
  - restores the spool to the last frame boundary on an error, or salvages the
    committed prefix when it cannot;
  - reserves and retries the final frame;
  - flushes what it captured before a failure;
  - admits a session only once spool capacity is reserved for it, under a
    per-identity cap of at most half the spool.

  A write failure now leaves a readable, verifiable TRUNCATED recording. The only
  exception is when the committed prefix itself cannot be read back. No user can
  use up the spool capacity of others.
- **Key wrap.** SLREC1 used a custom ECIES. SLREC2 seals the data key with RFC 9180
  HPKE base mode: DHKEM(P-256, HKDF-SHA256), HKDF-SHA256 and AES-256-GCM. Every
  writer and reader must pass the RFC 9180 test vectors for that suite.
  - The HPKE `info` commits to every header byte before the sealed key.
  - The writer's randomness is hedged as RFC 8937 describes, so a failing random
    number generator no longer means two recordings share a key.
- **Key identity.** SLREC1 objects did not say which customer key they need. SLREC2
  carries a key ID (the SHA-256 of the canonical public key), and forbids readers
  to try several keys. An object that opens under two keys therefore shows each
  conforming reader the same thing.
- **Header checks.** SLREC1 left the algorithm byte, the reserved byte and the
  length fields unauthenticated. Readers now reject an unknown algorithm or a
  non-zero flag as unsupported, and check the ephemeral key's point encoding
  themselves.
- **Authenticity.** The format is public-key encryption, so anyone holding the
  customer public key can build a well-formed object. SLREC2 readers report
  whether an object is authenticated against the Control Plane's recorded content
  digest. They never present a structurally valid but unauthenticated object, or
  an incomplete one, as verified.

The specification also covers:

- writer and reader algorithms whose check order is normative;
- a frame-count bound that lets the writer flush short frames on a timer, so a
  crash costs at most one flush interval, while keeping a reader's work per byte
  bounded;
- a stable error taxonomy;
- a threat table;
- the asciicast v2 profile of the payload. The payload now carries the recording
  ID, in a header record that may not repeat a member name. The profile
  describes how exec, SFTP, SCP, port forwarding and X11 appear in it;
- the format and cases of a shared test-vector file, which the Gateway's writer
  generates and all three readers run.

The byte format is frozen once a release writes it. The authenticity rules form a
separate profile that can gain verdicts without a new magic. An example is anchoring
an incomplete prefix by a header digest that the Control Plane records up front.

Section 10.6 adds an optional forensic flag, such as the decrypt tools'
`--forensic`, and its exit status `9`: an INCOMPLETE object whose verified
prefix the tool wrote, up to the last complete record, labelled INCOMPLETE.
It is never `0`. This is an additive change to the anchor profile; without
the flag every exit status is unchanged.

**The recording container has its conformance vectors.**
`contracts/recording/vectors/` holds the Section 16 vector set: the manifest
`slrec2-vectors.json` and the objects over 64 KiB in `objects/`. The Gateway's
writer generated them, with randomness injected; an independent reader accepted
every vector, and an independent writer reproduced every one that has writer
`inputs` byte for byte. Section 16.2 now says how a case with no object (HPKE,
nonce table, key canonicalisation, hedge tag), or with more than one object or key
set, appears in the manifest. Section 10.3 now pins how step 6 reads the payload's
header record: one RFC 8259 JSON text in UTF-8, so a byte-order mark, another
encoding, `NaN` or `Infinity` leave no recording ID (`MISMATCH(recording_id)`),
while an out-of-range number or an escaped unpaired surrogate does not, and no
`recording_id` value stands for "not applicable". The `record-header-*` vectors
cover each case.

`VERSIONING.md` and both READMEs now list the recording container as a contract.
It is versioned by its magic, not negotiated. A reader keeps reading a format for
as long as objects in it can be within retention.

The recording container adds a contract and moves no proto, OpenAPI or wire
definition of its own. Its readers use the `RecordingResource` fields described
above, and its key identifier is the canonical-key `fingerprintSha256` described
above. The one proto edit is a comment on `KEY_SEAL_ALGORITHM_RSA_OAEP_SHA256`:
SLREC2 reserves its own `alg` value 2 for a future hybrid post-quantum KEM, which
is unrelated to that enum value.

**The gRPC and wire contracts are frozen for 1.0.** Every proto change below is
additive and `buf breaking`-clean.

**gRPC 1.1 is the baseline, and the window `[1.0, 1.1]` is gone.** The move to
1.1 was the mTLS transport, so a peer that speaks only 1.0 has no client
certificate and could negotiate 1.0 and then call nothing. Every component now
advertises `[1.1, 1.1]`, and `protocol_min` is `max(1.1, MINOR - 1)`, so the
window first carries weight at 1.2. 1.0 is retired, never reused.

**Negotiation is enforced, not logged.** The Agent never negotiated: it sent a
1.0 range inside `EnrollAgent` and `RenewAgentIdentity`, and the Control Plane
never read it. Now the Agent calls `Handshake.Negotiate` before each of those
calls, and the Control Plane checks the range in them again, because they
change state. No common version is `FAILED_PRECONDITION` with a
`NoCommonVersion` binary trailer, before any join proof is consumed or any
generation moves. `handshake.proto` defines the trailer (it is not a
`google.rpc.Status` detail, which is what the old comment said), and no longer
describes a plaintext mode that the plane does not have. Both clients refuse a
`selected` version outside their own range. `contracts/conformance/grpc-negotiation-vectors.json`
pins the advertisement, the window rule, the resolution, and that client
check; a range that spans majors, is inverted, or is unset never resolves.

**A session has a hard end.** `DecisionContext.session_deadline_epoch_seconds`
(field 18) is the moment the Control Plane first allowed the session plus its
maximum duration (8 h by default). A re-authorization carries the same value,
and `grant_expiry` is never later than it. Until now the maximum duration was
folded into `grant_expiry` and moved forward on every re-authorization, and a
Gateway in `run_to_ttl` mode, the default for standing access, ends nothing at
`grant_expiry`, so a live shell had no upper bound at all. The Gateway now ends
the session at the deadline in every mid-session-expiry mode.

**Verification is over the transmitted bytes.** `authz.proto` now says it
normatively: a verifier checks the signature over `signed_context` as received
and decodes the context from those bytes, and never re-serializes. Only a
verifier that follows this rule sees a new `DecisionContext` field as additive.
`contracts/conformance/decision-context.json`, generated by `ctxgen` and
regenerated in CI, is the cross-language golden: a context with every field
set, the same context carrying a field no 1.x schema knows, and a tampered
copy.

**A clone detection reaches the Agent as one.** The Control Plane refused a
cloned Agent identity with a bare `FAILED_PRECONDITION`, which the Agent could
not tell from its other refusals, so it exited 4 and the shipped clone alert,
which keys on exit 3, never fired. `RenewAgentIdentity` now attaches
`AgentIdentityRefusal{reason: GENERATION_MISMATCH}` to that refusal, and to no
other.

**`FinalizeRecording` fits.** The SFTP and tunnel audit lists were unbounded,
and a long SFTP session pushed the request past the Control Plane's 64 KiB
inbound limit, which lost the recording's finalize. The Control Plane now
accepts request messages of at least 4 MiB. The Gateway bounds `sftp_audit` to
4096 entries and 1 MiB and `tunnel_audit` to 4096 entries and 512 KiB, keeps the
first entries it captured, and counts the rest in the new
`sftp_audit_omitted` (field 9) and `tunnel_audit_omitted` (field 10). The
`recording.finalize` audit event carries a non-zero count, so an incomplete
audit stream is visible.

**The Agent↔Gateway wire spec says what it meant.** `max_frame_bytes` bounds
`LENGTH`. The Agent applies the 1 MiB ceiling until it has accepted
`HELLO_ACK` and the negotiated value after it, and "without buffering" means at
the frame header or through WebSocket size limits, not after the whole message
has arrived. Every protocol error, from either peer, is `ERROR(PROTOCOL)` and
then close, and a received `ERROR` is never answered. The Agent checks that
`HELLO_ACK.selected` is the version the rule picks from both advertised
ranges. The negotiation vectors are JSON
(`wire/conformance/negotiation-vectors.json`, replacing the Markdown tables),
for the Gateway and the Agent to vendor and run. The conformance docs stop
naming one repo's error type and a `gen/` directory that does not exist.

**The device-flow confirmation can name the SSH target.**
`BeginDeviceFlowRequest` gains `requested_login` (field 2) and
`requested_node` (field 3): the login and node the Gateway parsed from the SSH
user name. The Control Plane's verification page now makes the user approve
explicitly, and on a shared NAT or VPN the SSH client's address is the user's
own, so the address alone cannot tell the user's login from an attacker's
(RFC 8628 §5.4). The target can. Both fields are display-only: the Control
Plane shows them and never authorizes by them. A Gateway that does not send
them leaves the target shown as unknown.

**A key is pinned after an OTP or device-flow login (FR-AUTH-10).** Until
now only an admin could pin a key, so a user without a user certificate
approved every connection in a browser. `ResolveOtpResponse` and
`PollDeviceFlowResponse` gain `pin_token` (fields 2 and 3): a single-use
token from the resolution that authenticated the connection.
`AuthorizeRequest` gains `pin_public_key_fingerprint` (field 11) and
`pin_token` (field 12).
- **Which key.** The fingerprint is that of a key the client signed with
  earlier in the same connection, with a signature the Gateway verified; a
  key that was only offered is never sent.
- **What the CP creates.** On ALLOW, the Control Plane consumes the token,
  which must match the calling Gateway, the identity and the source address,
  and creates or reissues the pin:
  - bound to the source address as a /32 (a /64 for IPv6);
  - expiring no later than the decision's grant;
  - with the decision's allowed logins as its principals.
- **What the request cannot choose.** Nothing in it chooses the pin's
  identity, principals, source or lifetime. A connection authenticated by a
  pin, a certificate or break-glass has no token, so it can never mint one.
  A bad token or fingerprint creates no pin and never changes the decision.
- **What admins see.** `PinResource` gains `origin` (`admin` or `auto`), and
  the `pin.create` audit row says which.
- **Revoked stays revoked.** A later login reissues the identity's unrevoked
  auto pin for the key. It never reinstates a revoked pin, whoever revoked it:
  it creates a new pin with a new id, and the revoked one stays as history.
  `POST /v1/pins` follows the same rule. A key with an unrevoked admin pin, a
  break-glass registration, or any pin for another identity, live, expired or
  revoked, gets no auto pin. That last rule stops a host holding a victim's
  forwarded agent from pinning the victim's key to its own identity; an admin
  can still pin such a key.

The proto fields are additive. `origin` is a new required response property,
also additive, so no `BREAKING-CHANGES.md` row.

**A ProxyJump host certificate needs a hop decision (W-95).** The Gateway
used to ask for a host certificate for whatever names it sent, authorized only
by its mTLS identity, so a Gateway could be made to hold a certificate the
client accepts for any host. The client checks that certificate before it
sends the login it wants, so a normal `Authorize` cannot come first.
- **The hop decision.** `AuthorizeRequest` gains `purpose` (field 13, enum
  `AuthorizePurpose`). With `AUTHORIZE_PURPOSE_PROXY_JUMP_HOP` and no login,
  the Control Plane decides whether the identity may reach the node at all:
  the node must be registered and active, no Lock may match, and the identity
  must have at least one login it may use there, inside
  `credential_principals` when that is set. A hop decision writes an
  `authz.decision` row with `purpose: proxy_jump_hop` and nothing else: no
  session row, no concurrency lease, no tokens and no node connection. Its
  record is a single-use hop authorization bound to the Gateway, the node
  and an expiry a few seconds out.
- **Purpose is signed.** `DecisionContext` gains `purpose` (field 19) and
  `hop_decision_id` (field 20). A session decision carries
  `AUTHORIZE_PURPOSE_SESSION`; a hop decision carries `PROXY_JUMP_HOP` and its
  id, with every session field empty. A Gateway accepts each kind only with
  its own purpose, and `UNSPECIFIED` only as a session decision. The Agent
  verifies no decision context; the `DecisionContext` comment says that if it
  ever does, it must refuse a hop decision as well.
  `decision-context.json` gains the `proxy_jump_hop` vector, and
  `jit_all_fields` now sets `purpose`.
- **Signing consumes it.** `SignGatewayHostCertificateRequest` gains
  `hop_decision_id` (field 3) and `node_id` (field 4), both required. The
  Control Plane signs once per hop decision, for the Gateway that obtained it,
  inside its window. The certificate names the node's registered name, plus
  `<name>.<suffix>` for each of the Control Plane's
  `sessionlayer.proxy-jump.host-cert-dns-suffixes` (none by default).
  `host_principals` (field 2) is deprecated and must be empty.

1.0 is a fresh install, so a request without `hop_decision_id`, or with
`host_principals`, is refused rather than served the old way. Every proto
change is additive and `buf breaking`-clean.

**`gateway-relay-v1` is EXPERIMENTAL.** Both ends are the Gateway, and it is
outside the compatibility promise; it may change in any minor release.

**`buf breaking` measures against the release.** `contracts/lint.sh` compared
the protos with `main`, so on `main` itself it compared main with main. It now
compares them with the release tag pinned in the script, fetched from GitHub,
so the consumers that run it on their vendored copy check the same baseline.

**The shared TLS sources build the *ring* provider themselves.** rustls
0.23.48 deprecates `rustls::crypto::ring::default_provider()`, because *ring*
has no post-quantum key exchange, and the consumers run clippy with
`-D warnings`, so they were held at rustls 0.23.47. `rust/tls.rs` now has
`ring_provider()`, which assembles the same provider from rustls's public
*ring* parts: the default cipher suites and key exchange groups, webpki's
*ring* signature algorithms, and *ring* for randomness and private keys.
`install_ring_provider()` and the pinned-certificate verifier in `rust/mtls.rs`
use it. A test holds it equal, field by field, to the one rustls builds, so an
upgrade that changes rustls's *ring* defaults fails there. Key exchange stays
classical. Moving to a post-quantum provider is a separate change. A consumer
now needs `ring` 0.17 and `rustls-webpki` 0.103 (feature `ring`) as direct
dependencies. Both are already in each consumer's lockfile. A consumer should
also call `tls::ring_provider()` wherever it called
`rustls::crypto::ring::default_provider()`.

**What the gRPC and wire changes ask of each consumer:**

- **Control Plane:** `ProtocolVersions` at `[1.1, 1.1]`; the range check and
  `NoCommonVersion` trailer in `EnrollAgent` and `RenewAgentIdentity`; reject
  ranges that span majors; field 18 anchored at session start, with
  `grant_expiry` capped by it; the `AgentIdentityRefusal` trailer on a
  generation mismatch; the inbound limit at 4 MiB; the omitted counts in the
  finalize audit detail; store `requested_login`/`requested_node` with the
  device flow and show them, escaped, on the confirmation page; run
  `contracts/lint.sh` before `mvnw verify`; register and resolve
  `sk-ssh-ed25519` break-glass keys; mint a break-glass token only when
  `sk_flags` asserts user presence and user verification, and audit and alert
  on a registered key presented without them; answer a ProxyJump hop decision
  and sign a host certificate only against one, single-use, for the node's
  registered name and the configured DNS aliases; set `DecisionContext.purpose`
  on every decision, and match the `proxy_jump_hop` vector.
- **Gateway:** advertise `[1.1, 1.1]`; negotiate before using every new
  channel; end a session at its deadline under every mode; bound the two
  audit lists; send the parsed target in `BeginDeviceFlow`; vendor and run
  both negotiation vector files and the decision-context golden; accept an
  `sk-ssh-ed25519` break-glass key, and refuse a break-glass signature that
  does not assert both user presence and user verification; send `sk_flags` in
  `ResolveBreakglassKeyRequest`, and still resolve a break-glass key whose flags
  are refused (so the Control Plane can audit it) while refusing that login;
  ask for a hop decision before every ProxyJump host certificate and send its
  `hop_decision_id` and `node_id`, never `host_principals`; accept a hop
  context only with purpose `PROXY_JUMP_HOP` and a session context only with
  `SESSION` or `UNSPECIFIED`; run the `proxy_jump_hop` vector.
- **Agent:** advertise gRPC `[1.1, 1.1]`; vendor `handshake.proto` and call
  `Negotiate` before enroll and renew; exit 3 on `GENERATION_MISMATCH`; bound
  inbound frames by the negotiated `max_frame_bytes` before buffering them;
  send `ERROR` before closing on a protocol error; check `HELLO_ACK.selected`;
  vendor and run both negotiation vector files.

## v0.3.1 - the comments say only what the schema cannot

A `PATCH` by this repo's own rule: contract-repo-only changes with no effect on any
consumer's API shape. No field, RPC, endpoint, enum value or constraint moved.

Every comment in the bundle was adjudicated individually - 449 comment blocks, each
with a recorded verdict - and survived only by stating something the generated code
does not, or by naming a catch a reasonable edit would break. 1386 comment lines
became 873. A `.proto` is the specification, so the normative rules stayed: enforced
ranges, MUST-rejects, single-use constraints, which side allocates a value, what an
empty value means. Field comments restating a field's name, type or cardinality went.

One correction, and it is why consumers should take this pin. `LockEvent.added` said
a pushed lock means "the Gateway adds it and immediately tears down any matching live
session" - unconditionally - while `LockMode` in the same file defines
`LOCK_MODE_BEST_EFFORT` as "blocks new issuance but does NOT forcibly tear down an
already-established session". An implementer following the `added` comment would tear
down exactly the sessions a BEST_EFFORT lock exists to leave running.

## v0.3.0 - the pin list answers the question an operator actually asks

Three defects found by standing a Control Plane up and driving the API, rather than
by reading the spec.

`GET /v1/pins` could not enumerate. `identity` was a required query parameter, so an
operator holding `user:manage` could ask "does this identity have pins" but never
"which pins exist" or "who still holds one" - the two questions offboarding and
incident review start from, and neither answerable without already knowing the
answer. `identity` is now optional: omitted lists every live pin, present filters to
one identity. Relaxing a required parameter invalidates no request an existing
client sends.

`ttlSeconds` was required on every rule, including a `deny`, where a grant lifetime
means nothing - a deny grants nothing and stays in force until the rule is changed.
It comes out of both `required` lists, and its description now states the real rule:
required for `effect: allow`, where it bounds the grant and its absence is a `422`
naming the field; ignored for `effect: deny`. No default is invented, because an
unbounded grant must never be inferred from silence.

The closed permission vocabulary gains `metrics:read`. The Control Plane's metrics
endpoint is authenticated but not authorized: a service account with no role
bindings at all reads the full meter set - fleet-wide live-session counts,
authorization error rates, CA-signer activity, session-limit denials - so every
machine identity the platform has ever issued can read it. Reusing `audit:read`
would be the worse trade, handing a scraper the entire audit trail to reach a gauge,
so the vocabulary widens by one member instead. It sits beside `audit:read`, the
other read-only view of the platform's own operation.

**A widened closed vocabulary is a change every copy of it must follow**: the
Control Plane's `PlatformPermissions.ALL`, the `platform_role.permissions` CHECK
constraint, the seeded admin role, and the Dashboard's role editor. A copy that
misses it rejects `metrics:read` as outside the vocabulary, and the permission is
ungrantable.

A MINOR bump, not a patch. Every change here is additive or relaxing and breaks no
existing client, but none of them is description-only: a new enum member moves the
generated Java enum and the TypeScript union, and both relaxations move generated
model and client signatures. The PATCH row requires zero effect on a consumer's
generated code, so it does not apply. The gRPC protocol stays `1.1`, the wire
protocol `1.0`, the OpenAPI URI major `v1`, and `info.version` `0.1.0`.

## v0.2.2 - six operations name the permission they enforce

`GET`/`POST /v1/pins`, `DELETE /v1/pins/{pinId}`, `POST`/`DELETE
/v1/service-accounts/{id}/credentials` and `GET /v1/jit-requests/{jitRequestId}`
are all platform-RBAC gated, and not one of them said gated on what. Four carried
no description at all; two said "Platform-RBAC gated + audited" and stopped there,
which is worse than silence - it tells a client a gate exists and withholds the one
fact needed to pass it. The five pin and credential operations name `user:manage`,
the JIT read names `request:approve`, and each was read out of the controller that
enforces it rather than inferred from its neighbours.

The four missing descriptions are written. `POST /v1/jit-requests` already stated
outright that it is open to any authenticated principal and is unchanged, but with
the JIT read naming its permission the pair no longer reads as though the whole
resource were ungated.

Every platform-RBAC-gated operation on the surface now names its permission. The
three that name none do so by design: `POST /v1/oauth2/token` and
`POST /v1/auth/device` carry their own security schemes, and the JIT submission is
deliberately open.

A PATCH bump: descriptions only. No path, schema, property, enum member or
`required` list moved, and `info.version` stays `0.1.0`.

## v0.2.1 - a validator refuses the empty anchor set, not only a reader

`NodeHostAnchorsRequest` stated in prose that at least one of `hostCertificate` /
`pinnedHostKey` is required, and left the rule for a human to apply. Over exactly
two declared properties with `additionalProperties: false`, `minProperties: 1`
says the same thing where a spec-driven client validator will actually check it -
before the request reaches a server that would only refuse it. The prose stays,
because the prose is what says why an empty set can never be accepted.

A PATCH bump: no property, path, enum member or `required` list moved, and the
keyword reaches neither generator - the Java models carry no constraint for it and
`openapi-typescript` emits types only - so no consumer's generated code changes.
`info.version` stays `0.1.0`.

## v0.2.0 - the refusals become visible and the anchorless node becomes repairable

`AuthorizeRequest` gains `credential_principals`, the logins the presented
outer-leg credential is scoped to. The Gateway already reduces on that scope, but
locally and before it asks - so a scoped credential used for a login outside its
scope was refused with no decision record written anywhere, and the refusal an
auditor most wants to see was the one nobody could. The field is a deny-only
reducer like `source_ip`: it can suppress an allow, never widen one, and empty
means unscoped. The Gateway keeps its local reduction as a backstop, so a caller
that omits the field still cannot obtain an out-of-scope allow - it forfeits only
the audit record, which is what it had before.

`GET` and `PUT /v1/nodes/{nodeId}/host-anchors` are the repair path for a node
with no host-identity anchor. An Agent that joins under a name nobody registered
has its node created for it with neither a host certificate nor a pinned host key,
and the Gateway never trusts a host on first use, so every session to that node
aborts. No call could fix it: the only escape was to abandon the name. `PUT`
replaces the anchor set atomically and refuses an empty one, because a node
without an anchor does not fall back to trust-on-first-use - it stops working.
Gated on `node:enroll`, the permission that writes the same anchors at
registration.

`NodeResource.health` and `owningGateway` now describe a derivation instead of a
stored value. They are computed per request from `runtime.presence` and the node's
anchors: an anchorless node is `unhealthy` before anything else is considered, an
agent node is `healthy` / `unreachable` / `unknown` by how fresh its owner's
heartbeat is, and an agentless node is `unknown` permanently - the Control Plane
holds no liveness signal for a node it dials on demand, and that `unknown` is not
a fault the reader should go looking for.

The repo's own gate now regenerates `frames.json` and fails when the committed
golden differs from what `framegen` produces. Both Rust consumers check their wire
codecs against that file, so a proto change without a regeneration left two green
suites measuring bytes that had stopped describing the contract.

A MINOR bump: one protobuf field with a fresh number, one new path, and
description text. The gRPC protocol stays `1.1` - a field added within an
already-bumped minor does not move the number again - the wire protocol stays
`1.0`, and the OpenAPI URI major stays `v1` with `info.version` `0.1.0`.

## v0.1.3 - three constraints stated in the present tense

The last of the build provenance in this half of the bundle: the wire spec's
`0x21` / `0x30` reservation notes, the versioning policy's account of how a host
anchor used to be reachable, and the enrollment-token endpoint's reference to the
raw `INSERT` the install guide once required. Each recorded how something used to
be done, which a reader cannot act on.

Where the note left a live constraint behind, the constraint is kept and stated in
the present tense; where it did not, the note goes. Prose only.

This release exists because the commit carrying it was written two minutes after
`v0.1.1` was pushed and was therefore not in the merge - a stranding this repo has
hit before, since it merges earliest and its branch keeps moving underneath.

## v0.1.2 - the relay client says why it is hand-rolled

`gateway-relay-v1.md` told the reader to "see the supply-chain rationale" for why
the reference NATS client is hand-rolled. That rationale is a page in a different
repository, named nowhere and linked nowhere, so the pointer resolved for nobody.
The document now states the reason: hand-rolling keeps an entire TLS stack out of
the dependency graph.

A PATCH bump, and the same defect as v0.1.1 in a form no id-shaped pattern could
find - the pointer had no identifier in it at all.

## v0.1.1 - the contracts stop citing documents that do not ship

Every citation of the design and requirements documents comes out of the proto
comments, the OpenAPI descriptions, the wire specifications and the contract
READMEs: `FR-*` / `NFR-*` requirement ids, bare `§x.y` and `Design §x.y`
sections, `D<n>` decision ids, and the internal invariant and build-history
notes. Those documents ship in no SessionLayer repository, so a reader who
followed one arrived nowhere - while the citation's shape claimed there was
somewhere to arrive. Where the citation was the whole content of a comment, the
rule it pointed at is written down in its place.

Resolvable references are untouched: `RFC <n>` and its sections, the OpenID
Connect specifications, `CVE` / `GHSA` / `RUSTSEC` advisories, cross-references
between the documents in this bundle (`VERSIONING.md §2`,
`agent-gateway-v1.md §3`), and the `R1`-`R5` row labels the conformance page
defines for itself.

A PATCH bump: description and comment text only. No schema, path, enum member,
`required` list, field number, RPC or wire type changed, and `info.version`
stays `0.1.0`. A consumer that regenerates sees the new text in its generated
documentation comments; no generated type moves.

## v0.1.0 - an agent-connected node can be registered with its host anchor

`RegisterNodeRequest` gains `connectorKind` (`agentless` | `agent`, default
`agentless`), and `address` moves out of `required` because an `agent` node is
reached through the Agent's own outbound channel and must not carry a dial
address. The host anchor - at least one of `hostCertificate` / `pinnedHostKey` -
is now stated as a requirement of both kinds, which is what the Gateway has
always enforced: it runs the same no-TOFU host verification on the inner leg
however it reached the node, so an agent node with no anchor aborts every
session. Before this, the only way to give one an anchor was a direct database
write.

A MINOR bump: the new property is optional and defaults to the previous
behaviour, and relaxing `address` from required widens what a server accepts
without invalidating any request an existing client sends. The OpenAPI URI major
stays `v1` and `info.version` stays `0.1.0`; no protobuf or wire contract is
touched.

## v0.0.3 - `aws_kms` signs

`CaBackend` now documents `aws_kms` as a backend that signs rather than an
unimplemented seam, and `RotateCaRequest` states the `keyReference` grammar it
requires: a KMS key ARN, with alias ARNs refused because `kms:UpdateAlias`
repoints an alias invisibly to the Control Plane and would swap the signing key
underneath a CA whose public half is already distributed to every node.

Descriptions only. The `CaBackend` enum is unchanged - `aws_kms` has been a
member since v0.0.1, because the stored backend set is deliberately wider than
the usable one and is never narrowed.

## v0.0.1 - initial release

The first tagged bundle of the SessionLayer cross-repo contracts: the CP ↔
Gateway gRPC contract (`contracts/proto/`, `ProtocolVersion` 1.1), the Agent ↔
Gateway and Gateway ↔ Gateway wire protocols (`contracts/wire/`, both frozen
at 1.0), and the complete Control Plane REST surface (`contracts/openapi/`,
URI major `v1`, `info.version` 0.1.0).

**The gRPC contract** covers connect-time version negotiation; mTLS-based
Gateway and Agent identity (enroll/renew, generation-counter revocation);
data-plane authorization with a signed decision context; outer-leg credential
resolution, including the IdP-independent break-glass path (FIDO2 primary,
offline codes fallback); session recording (short-lived WORM upload
credentials, customer-held-key sealing so the platform cannot decrypt); the
fleet-wide lock deny-list feed; JIT and break-glass access models; host-cert
signing for the ProxyJump host-identity path; HA presence and Gateway↔Gateway
coordination; and session-lease/idle-timeout enforcement.

**The wire protocols** cover the outbound-agent dial-back model
(Agent↔Gateway, `wire/agent-gateway-v1.md`) and the peer-relay byte bridge
used for HA node routing (Gateway↔Gateway, `wire/gateway-relay-v1.md`), both
framed binary protocols over mutually-authenticated WebSocket with their own
version negotiation, independent of the gRPC plane. `wire/conformance/`
carries machine-checkable golden frames and negotiation vectors so each
consumer's own CI catches wire drift without needing a peer binary.

**The OpenAPI contract** covers the full config-resource surface (rules,
roles, role-bindings, CAs, service accounts, node policies, capability/JIT/
break-glass policies, session-limit policies), runtime resources (nodes,
sessions, session leases, gateways, join-tokens, gateway-enrollment-tokens),
the audit-event and recording read/replay/export/retention surface, and the
operator-settings singleton (including the customer recording key and CA
public-key/trust-anchor exports). Conventions are uniform across the surface:
cursor pagination, an `Idempotency-Key` header on mutating operations, RFC
9457 problem-document errors, and platform-RBAC gating with audit logging on
every write.

`contracts/VERSIONING.md` is the authoritative statement of how the three
contracts version independently and stay compatible across an N-1 window.
