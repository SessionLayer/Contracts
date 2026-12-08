# Accepted breaking changes to the OpenAPI contract

The `gate` job runs `scripts/openapi-breaking.py`. It compares
`contracts/openapi/openapi.yaml` with the same file at the most recent release
tag reachable from the commit, using a pinned `oasdiff`, and fails on every
change that `oasdiff breaking` reports at WARN or ERR level. A break gets through
only when this file accepts it, in the section for that tag, in a pull request a
reviewer has approved.

The gate also fails when:

- a row accepts nothing in the current diff, so a stale or mistyped row cannot
  linger;
- the baseline tag is a final release (no `-` in it) and the accepted breaks are
  not matched by a major bump of `info.version`, as `contracts/VERSIONING.md`
  requires.

When a new tag is cut, its section starts empty and the older sections stop
applying. They stay below as the record of what each release broke.

## Format

Each section is `## Against <tag>` followed by one or more fenced `allow`
blocks. A row is four fields separated by ` | `:

```text
<oasdiff rule id> | <METHOD /path, or * for any operation, or - for a change outside paths> | <text> | <reason>
```

A row accepts a change when the rule id is equal, the operation matches, and
`<text>` occurs in oasdiff's message for the change. `oasdiff breaking --format
singleline` prints each message. Keep `<text>` as specific as the change, and
name the work item in `<reason>`. Lines starting with `#` are comments.

## Against v2.0.0-alpha.19

```allow
# W-42: CaBackend gains `external`, a trust-only user CA. Every response that
# carries a CA's backend, and the operator settings' defaultCaBackend, can now
# hold the new value; a client switching over the enum needs a case for it.
response-property-enum-value-added | * | added the new `external` enum value to the | W-42: an external CA that only the user-certificate login trusts, never signs through
```

## Against v2.0.0-alpha.13

```allow
# W-134 follow-up: ServiceAccount.keyReference was stored and never read.
request-property-removed | POST /v1/service-accounts | removed the request property `keyReference` | W-134: an operator's note the Control Plane stored and never used to authenticate
request-property-removed | PUT /v1/service-accounts/{serviceAccountId} | removed the request property `keyReference` | W-134: an operator's note the Control Plane stored and never used to authenticate
```

## Against v2.0.0-alpha.9

```allow
# W-134: a private_key_jwt credential registered by JWKS URI could never
# authenticate; 1.0 takes public keys only.
request-property-removed | POST /v1/service-accounts/{serviceAccountId}/credentials | removed the request property `jwksUri` | W-134: the Control Plane never fetched a JWKS, so such a credential could never authenticate
```

## Against v0.3.1

These are the removals and corrections that turn the 0.x surface into the
OpenAPI `1.0.0` contract shipped in the `v2.0.0` bundle.

```allow
# W-32: REST mTLS is removed (Q-5=a). The scheme leaves the global security list,
# so oasdiff reports it once per operation; this row covers exactly that change.
api-security-removed | * | the endpoint scheme security `mtls` was removed from the API | W-32: no TLS listener ships, so REST mTLS could never authenticate
api-path-removed-without-deprecation | POST /v1/auth/device | API path removed without deprecation | W-32: needed REST mTLS; the Gateway starts device flows over gRPC OuterLegAuth
api-path-removed-without-deprecation | POST /v1/auth/device/poll | API path removed without deprecation | W-32: its only producer of device codes was POST /v1/auth/device
request-property-enum-value-removed | POST /v1/service-accounts | removed the enum value `mtls` of the request property `authMethod` | W-32: mtls credentials could never authenticate
request-property-enum-value-removed | PUT /v1/service-accounts/{serviceAccountId} | removed the enum value `mtls` of the request property `authMethod` | W-32: mtls credentials could never authenticate
request-property-enum-value-removed | POST /v1/service-accounts/{serviceAccountId}/credentials | removed the enum value `mtls` of the request property `credentialType` | W-32: mtls credentials could never authenticate
request-property-removed | POST /v1/service-accounts/{serviceAccountId}/credentials | removed the request property `certificateFingerprint` | W-32: only the mtls credential type used it
```

```allow
# W-33: enum values nothing can produce.
request-property-enum-value-removed | * | removed the enum value `ed25519` of the request property `algorithm` | W-33: no CA backend signs Ed25519
request-property-enum-value-removed | * | removed the enum value `rsa-2048` of the request property `algorithm` | W-33: no CA backend signs RSA
request-property-enum-value-removed | * | removed the enum value `rsa-4096` of the request property `algorithm` | W-33: no CA backend signs RSA
request-property-enum-value-removed | PUT /v1/operator-settings/recording-customer-key | removed the enum value `rsa_oaep_sha256` of the request property `sealAlgorithm` | W-33: the Gateway seals with ECIES P-256 only, and SLREC2 assigns no RSA algorithm
```

```allow
# W-34: fields that were stored and never read.
request-property-removed | POST /v1/service-accounts | removed the request property `tokenTtlSeconds` | W-34: every machine token has the Control Plane's token TTL
request-property-removed | PUT /v1/service-accounts/{serviceAccountId} | removed the request property `tokenTtlSeconds` | W-34: every machine token has the Control Plane's token TTL
request-property-removed | POST /v1/breakglass-policies | removed the request property `alertTarget` | W-34: break-glass always raises breakglass.authenticated
request-property-removed | POST /v1/breakglass-policies | removed the request property `recordingStrict` | W-34: break-glass sessions are always strictly recorded
request-property-removed | POST /v1/breakglass-policies | removed the request property `reviewRequired` | W-34: every activation always awaits review
request-property-removed | POST /v1/breakglass-policies | removed the request property `authPath` | W-34: both break-glass paths are always available
response-required-property-removed | * | alertTarget` from the response | W-34: removed from BreakglassPolicyResource
response-required-property-removed | * | recordingStrict` from the response | W-34: removed from BreakglassPolicyResource
response-required-property-removed | * | reviewRequired` from the response | W-34: removed from BreakglassPolicyResource
response-required-property-removed | * | authPath` from the response | W-34: removed from BreakglassPolicyResource
api-removed-without-deprecation | PUT /v1/breakglass-policies/{breakglassPolicyId} | API removed without deprecation | W-34: a break-glass policy has no mutable field left
```

```allow
# W-31: the token endpoint follows RFC 6749.
request-body-media-type-removed | POST /v1/oauth2/token | removed the media type `application/json` from the request body | W-31: RFC 6749 §4.4.2 form encoding
response-media-type-name-generalized | POST /v1/oauth2/token | media type `application/problem+json` was changed to a more general media type `application/json` | W-31: 400 and 401 carry the RFC 6749 §5.2 error object
api-security-component-oauth-token-url-changed | - | flow token url changed from `https://controlplane.sessionlayer.example/oauth2/token` to `/v1/oauth2/token` | W-31: the old URL was a wrong path under a placeholder host
```
