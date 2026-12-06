# Changelog

All notable changes to this repo's contract bundle are documented here. The
version here is a **bundle tag** for this repo, independent of (but mapped
against) the three sub-contracts' own versions - see `README.md` "Tag scheme"
and `contracts/VERSIONING.md` for what each number means and how it moves.

## Unreleased - the REST contract becomes OpenAPI 1.0.0, and the recording container is specified

`info.version` moves from `0.1.0` to `1.0.0`: this is the REST contract the 1.0
components ship with. Before freezing it, this change takes out what could never
work, makes the token endpoint an OAuth endpoint that OAuth clients can talk to,
and puts a gate in front of every later break. Breaking for consumers, and the
reason the next bundle is a MAJOR (`v2.0.0`). The gRPC protocol stays `1.1`, the
wire protocol `1.0` and the URI major `v1`. The only proto change is a comment.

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
method.

**Service-account credentials expire by default.** A `client_secret` lives 90
days unless the request asks for less, and never more than 365. A
`private_key_jwt` credential lives 365 days by default; it is non-expiring only
with an explicit, audited `nonExpiring: true`.
`GET /v1/service-accounts/{id}/credentials` lists credentials, and
`expiringSoon` marks those with under 14 days left, so rotation by overlap can
be planned.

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
`sftp.audit_incomplete`, and the reserved `audit.checkpoint`.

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

`VERSIONING.md` and both READMEs now list the recording container as a contract.
It is versioned by its magic, not negotiated. A reader keeps reading a format for
as long as objects in it can be within retention.

The recording container adds a contract and moves no proto, OpenAPI or wire
definition of its own. Its readers use the `RecordingResource` fields described
above, and its key identifier is the canonical-key `fingerprintSha256` described
above. The one proto edit is a comment on `KEY_SEAL_ALGORITHM_RSA_OAEP_SHA256`:
SLREC2 reserves its own `alg` value 2 for a future hybrid post-quantum KEM, which
is unrelated to that enum value.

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
