# Session Recording Container - SLREC2 (specification)

**Status:** normative contract for the 1.0 recording format. Once a released
Gateway writes SLREC2, the byte layout, the cryptographic parameters and the
reader rules in this document are frozen. Section 14 says what may still change.

**Parties.** The **Gateway** writes the object. The **Dashboard** player and
offline tools (the export decryptor and any customer tooling) read it. The
**Control Plane** records the values that anchor the object's authenticity, but
never sees the plaintext or the data key (`recording.proto`, `Recording` service).

**Scope.** This document specifies:

- the byte format of a sealed recording object;
- its key schedule;
- the writer and reader algorithms;
- the error taxonomy;
- the plaintext payload carried inside the object (Section 12).

It does not cover upload credentials, WORM retention or REST access. Those live in
`proto/.../recording.proto` and `openapi/openapi.yaml`.

---

## 1. Conventions

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD",
"SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this
document are to be interpreted as described in BCP 14 [RFC2119] [RFC8174] when,
and only when, they appear in all capitals, as shown here.

Every section is **normative** unless its heading says **(informative)**.
Paragraphs that begin "Note:" are informative wherever they appear.

- Integers are unsigned and **big-endian**: `u8`, `u16`, `u32`, `u64`.
- `a || b` is byte-string concatenation. `x[i..j)` is bytes `i` (inclusive) to
  `j` (exclusive) of `x`. `|x|` is the length of `x` in bytes.
- `0^n` is `n` zero **bytes**.
- Quoted labels such as `"SLREC2"` are ASCII byte strings with no terminator
  and no length prefix.
- `SHA-256` is the hash function of FIPS 180-4.
- `AES-256-GCM-Encrypt(key, nonce, plaintext, aad)` and its `Decrypt` are
  `AEAD_AES_256_GCM` from [RFC5116] Section 5.2. The nonce is 12 bytes and the tag is
  16 bytes. The output is the ciphertext followed by the tag, so it is exactly 16
  bytes longer than the plaintext. `Decrypt` either returns the plaintext or fails.
- `HKDF-SHA256(salt, ikm, info, L)` is HKDF [RFC5869] with SHA-256.
- Hex values are lowercase when displayed.

---

## 2. Overview (informative)

```
object  = header || data_frame* || final_frame

header  = common header (44 bytes)             magic, alg, flags, frame_pt_max, kid
          || key block for alg 1 (129 bytes)   ephemeral key, wrapped data key

frame   = type (1) || ct_len (u32) || ciphertext (ct_len bytes)
            type 0x00 DATA  : AES-256-GCM over a slice of the payload
            type 0x01 FINAL : AES-256-GCM over the 49-byte trailer
```

**Key hierarchy.** The customer holds a P-256 key pair. The Control Plane holds
only the public half and hands it to the Gateway at `BeginRecording`. For each
recording the Gateway:

1. draws a fresh 256-bit **data key** and a fresh ephemeral P-256 key;
2. derives a **KEK** from ECDH(ephemeral, customer public key);
3. wraps the data key under the KEK;
4. encrypts the payload in frames under the data key.

Only the customer private key can unwrap the data key.

**What the format guarantees by itself.** Frames cannot be reordered, dropped,
duplicated or spliced between objects without detection. Every header byte before
the wrapped key is authenticated. A final frame proves that the writer closed the
object, and it carries the writer's account of what it wrote: status, plaintext
length and hash-chain head. An object without one is INCOMPLETE.

**What it cannot guarantee.** Anyone holding the customer public key can produce a
well-formed object that decrypts cleanly, because ECIES has no sender
authentication. A recording is **authentic** only when its bytes match the
`content_digest` that the Control Plane recorded, write-once and audit-chained, at
`FinalizeRecording`. Readers MUST check it whenever a Control Plane record is
available (Section 10).

The frame construction is an instance of the STREAM pattern of [HRRV15]. Each
frame's nonce and associated data carry its position and a final-frame flag, so
the plaintext can be released frame by frame while truncation and reordering are
still detected.

---

## 3. Constants and limits

| Name | Value | Meaning |
|---|---|---|
| `MAGIC` | `53 4C 52 45 43 32` (`"SLREC2"`) | Container identifier and version |
| `ALG_ECIES_P256_AES256GCM` | `0x01` | The only `alg` value defined (Section 5.3) |
| `COMMON_HEADER_LEN` | 44 | Bytes `[0..44)`, the same layout for every `alg` |
| `HEADER_LEN` | 173 | Total header length for `alg = 1` |
| `WRAP_AAD_END` | 125 | Header bytes `[0..125)` are authenticated by the key wrap |
| `EPH_PUB_LEN` | 65 | Uncompressed P-256 point |
| `WRAPPED_KEY_LEN` | 48 | 32-byte data key + 16-byte tag |
| `FRAME_HEADER_LEN` | 5 | `type` (1) + `ct_len` (4) |
| `TAG_LEN` | 16 | AES-GCM tag |
| `FRAME_PT_MAX_MIN` | 1 | Smallest legal `frame_pt_max` |
| `FRAME_PT_MAX_MAX` | 1 048 576 (2^20) | Largest legal `frame_pt_max` |
| `TRAILER_LEN` | 49 | Plaintext of the final frame |
| `FINAL_CT_LEN` | 65 | `TRAILER_LEN + TAG_LEN` |
| `FINAL_FRAME_LEN` | 70 | `FRAME_HEADER_LEN + FINAL_CT_LEN`, the size of the final frame in the object |
| `MIN_OBJECT_LEN` | 243 | `HEADER_LEN + FINAL_FRAME_LEN`: a well-formed object with no data frames |
| `MAX_OBJECT_LEN` | 274 877 906 944 (2^38) | Largest legal object, in bytes |

Derived bounds:

- A data frame occupies 22 to 1 048 597 bytes in the object (`5 + 1 + 16` to
  `5 + 2^20 + 16`).
- An object holds fewer than 2^34 frames, because `MAX_OBJECT_LEN / 22 < 2^34`.
- The total payload length is below 2^38 bytes.

`MAX_OBJECT_LEN` is a format limit. It is set by the AES-GCM usage bound in
Section 7.7, not by any deployment. Writers SHOULD use a much smaller per-object
budget (Section 9.6).

---

## 4. Customer key and key identifier

### 4.1 Customer key

The customer key is an ECDSA/ECDH key pair on NIST P-256 (secp256r1). The Control
Plane distributes the public half as a DER `SubjectPublicKeyInfo` in
`CustomerKey.public_key`, with `algorithm =
KEY_SEAL_ALGORITHM_ECIES_P256_HKDF_SHA256_AES256GCM` (`recording.proto`).

A writer MUST refuse to record if:

- `CustomerKey.algorithm` has any other value; or
- the key is not a valid P-256 point. That means not on the curve, coordinates not
  below the field prime, or the point at infinity.

Note: the `alg` byte in the object (Section 5.3) is a codepoint of this format. It
is not a copy of the `KeySealAlgorithm` enum. Both happen to be 1 for this
construction, and enum value 2 (`RSA_OAEP_SHA256`) has no SLREC2 meaning.

### 4.2 Canonical encoding

The canonical encoding of a P-256 public key `Q = (X, Y)` is the 91-byte DER
`SubjectPublicKeyInfo` that uses:

- algorithm `id-ecPublicKey` (1.2.840.10045.2.1);
- the `namedCurve` parameter `secp256r1` (1.2.840.10045.3.1.7) [RFC5480] Section 2.1.1;
- the uncompressed point form [RFC5480] Section 2.2.

Byte for byte, it is this fixed 26-byte prefix followed by the 65-byte point:

```
CANONICAL_SPKI(Q) = 30 59 30 13 06 07 2A 86 48 CE 3D 02 01
                    06 08 2A 86 48 CE 3D 03 01 07 03 42 00
                    || 04 || X (32 bytes) || Y (32 bytes)
```

`X` and `Y` are left-padded with zeros to exactly 32 bytes each.

The same key can arrive in other valid encodings: a compressed point (`02`/`03`
prefix, 59 bytes), or a non-minimal DER that a lenient parser accepts. Every party
that computes a key identifier MUST first decode the point and then re-encode it
as `CANONICAL_SPKI`. It MUST NOT hash the bytes it received.

### 4.3 Key identifier (`kid`)

```
kid = SHA-256(CANONICAL_SPKI(Q))          32 bytes
```

The `kid` lets a reader pick the right private key without trying several
(Section 10.4). It is also bound into the key derivation and the key-wrap AAD
(Section 6), so an edited `kid` fails authentication.

### 4.4 Control Plane obligations

The Control Plane publishes an audited fingerprint of the customer recording key:
`RecordingCustomerKey.fingerprintSha256` in the OpenAPI contract, "Lowercase hex
SHA-256 over the DER SubjectPublicKeyInfo". The same resource returns the public key
as "the exact text that was submitted".

Operators match recordings to keys by comparing that fingerprint with `kid`, so the
two MUST be equal for the same key. A Control Plane MUST therefore reject a submitted
customer key whose DER is not exactly `CANONICAL_SPKI` of its point. Rejecting,
rather than re-encoding, keeps both OpenAPI promises: the stored text is the
submitted text, and its fingerprint is the `kid`.

The Control Plane SHOULD record, on the recording's metadata row, the `kid` of the
key it returned at `BeginRecording`, and SHOULD expose it to readers (Section 13).
The Gateway still computes `kid` from the decoded point (Section 4.2), so a
non-canonical key that reached it some other way still yields the right `kid`.

---

## 5. Header

### 5.1 Layout

| Offset | Size | Field | Value / constraint |
|---:|---:|---|---|
| 0 | 6 | `magic` | `53 4C 52 45 43 32` (`"SLREC2"`) |
| 6 | 1 | `alg` | `0x01` |
| 7 | 1 | `flags` | `0x00` |
| 8 | 4 | `frame_pt_max` | `u32`, 1 ≤ value ≤ 1 048 576 |
| 12 | 32 | `kid` | Section 4.3 |
| 44 | 2 | `eph_len` | `u16`, MUST be 65 (`00 41`) |
| 46 | 65 | `eph_pub` | `04 \|\| X \|\| Y`, the writer's ephemeral P-256 public key, uncompressed |
| 111 | 12 | `wrap_nonce` | 12 bytes from a CSPRNG |
| 123 | 2 | `wrap_len` | `u16`, MUST be 48 (`00 30`) |
| 125 | 48 | `wrapped_key` | Section 6.3 |
| 173 | - | (first frame) | |

Bytes `[0..44)` are the **common header**. Their layout is the same for every
`alg` value, now and in any future revision, so that a reader that does not
support an object's `alg` can still report its `kid` and `frame_pt_max`. Bytes
`[44..173)` are the **key block** for `alg = 1`. A future `alg` value may define a
different key block.

### 5.2 Field rules

- **`magic`.** It identifies both the container and its version. There is no
  separate version byte. A reader MUST reject an object whose first six bytes are
  not `MAGIC` as `unsupported_format`.
- **`alg`.** A writer MUST write `0x01`. A reader MUST reject any other value as
  `unsupported_alg`.
- **`flags`.** All eight bits are reserved. A writer MUST write `0x00`. A reader
  MUST reject any non-zero value as `unsupported_flags`. The key wrap
  authenticates the byte (Section 6.3), so a flag that a future revision defines
  cannot be stripped without detection.
- **`frame_pt_max`.** The largest plaintext a data frame of this object may carry.
  A writer MUST write a value in `[1, 1 048 576]`. A reader MUST reject a value
  outside that range as `malformed_header`, and uses the value to bound `ct_len`
  before it allocates (Section 10.3).
- **`kid`.** Section 4.3.
- **`eph_len`, `eph_pub`.** `eph_len` MUST be 65 and `eph_pub[0]` MUST be `0x04`.
  `eph_pub` MUST decode to a valid P-256 point. Section 6.1 defines the validation.
  The compressed form is not permitted: the key derivation hashes these exact
  bytes, so the encoding is fixed.
- **`wrap_nonce`.** 12 bytes from a CSPRNG, written once per object.
- **`wrap_len`, `wrapped_key`.** `wrap_len` MUST be 48.

### 5.3 `alg` registry

| Value | Meaning |
|---|---|
| `0x00` | Invalid. Never assigned. |
| `0x01` | ECDH on P-256, HKDF-SHA256, AES-256-GCM key wrap and AES-256-GCM frames, as specified in this document |
| `0x02`-`0xFF` | Unassigned. Assigned only by a revision of this document, never reused. |

### 5.4 `flags` registry

No bits are assigned. A bit is assigned only by a revision of this document.

---

## 6. Key schedule (`alg = 1`)

### 6.1 Ephemeral key and ECDH

The writer generates a fresh P-256 key pair `(e, E)` from a CSPRNG for every
object, and MUST NOT reuse it for another object. It computes:

```
Z = x-coordinate of (e * Q), as exactly 32 bytes, big-endian, left-padded with zeros
```

where `Q` is the customer public key. This is the Diffie-Hellman output `DH()` of
[RFC9180] Section 4.1 for P-256, whose length `Ndh` is 32, "corresponding to the
x-coordinate of the resulting elliptic curve point".

The reader, holding customer private scalar `d`, computes `Z = x(d * E)` the same
way.

**Validation.** Before the ECDH, both sides MUST perform partial public-key
validation on the other side's public key, as [RFC9180] Section 7.1.4 requires:

> "For P-256, P-384, and P-521, senders and recipients MUST perform partial public
> key validation on all public key inputs, as defined in Section 5.6.2.3.4 of
> [keyagreement]. This includes checking that the coordinates are in the correct
> range, that the point is on the curve, and that the point is not the point at
> infinity."

The writer validates `Q`. The reader validates `E`. A reader that finds `E` invalid
MUST report `malformed_header`. Both sides MUST also abort if the ECDH result is the
point at infinity. Since P-256 has cofactor 1 and the inputs are validated, that
cannot happen for an honest pair.

Note: an implementation that converts `Z` to an integer and back MUST keep the
leading zero bytes. Roughly one object in 256 has `Z[0] = 0x00`, and a vector pins
this case (Section 16).

### 6.2 KEK derivation

```
kek_info = "SessionLayer/recording/SLREC2/kek" || eph_pub || kid       (33 + 65 + 32 = 130 bytes)
KEK      = HKDF-SHA256(salt = empty, ikm = Z, info = kek_info, L = 32)
```

- **Salt.** Empty. [RFC5869] Section 2.2 says of the salt: "if not provided, it is set
  to a string of HashLen zeros". An empty salt and a 32-byte all-zero salt give the
  same HMAC key, so either spelling is conformant. The extract step of HPKE's DHKEM
  ([RFC9180] Section 4.1, `LabeledExtract("", "eae_prk", dh)`) also uses an empty salt.
- **Info.** It binds the ephemeral public key and the recipient key identifier.
  This mirrors DHKEM's `kem_context = concat(enc, pkRm)` ([RFC9180] Section 4.1).
  `kid` stands in for `pkRm`, because it is a collision-resistant function of
  `pkRm`. Every component has a fixed length, so the concatenation is unambiguous.

### 6.3 Data key and key wrap

```
data_key    = 32 bytes from a CSPRNG, fresh for every object
wrap_aad    = "SessionLayer/recording/SLREC2/wrap" || header[0..125)      (34 + 125 = 159 bytes)
wrapped_key = AES-256-GCM-Encrypt(KEK, wrap_nonce, data_key, wrap_aad)  (48 bytes)
```

`header[0..125)` runs from the first byte of `magic` to the last byte of `wrap_len`.
It covers `alg`, `flags`, `frame_pt_max`, `kid`, `eph_len`, `eph_pub`, `wrap_nonce`
and `wrap_len`. The writer encodes those fields first, then computes `wrapped_key`
over them.

The reader MUST compute `wrap_aad` from the bytes it read, not from re-encoded
values. A failed decryption is `header_auth_failed`. The decrypted data key MUST be
exactly 32 bytes; it always is when the tag verifies, because `wrap_len` is fixed.

The KEK is used for exactly one AEAD encryption. The writer MUST erase `e`, `Z` and
`KEK` once `wrapped_key` is computed. It MUST erase `data_key` once the final frame
is sealed.

### 6.4 Parameter summary

| Parameter | Value |
|---|---|
| Curve | NIST P-256 (secp256r1) |
| Ephemeral public key encoding | SEC 1 uncompressed point, 65 bytes |
| ECDH output | x-coordinate, 32 bytes, big-endian |
| KDF | HKDF-SHA256 |
| KDF salt | empty (equivalently 32 zero bytes) |
| KDF info | `"SessionLayer/recording/SLREC2/kek" \|\| eph_pub \|\| kid` |
| KEK length | 32 bytes |
| Key wrap | AES-256-GCM, 12-byte random nonce, 16-byte tag |
| Wrap AAD | `"SessionLayer/recording/SLREC2/wrap" \|\| header[0..125)` |
| Data key | 32 bytes, CSPRNG, one per object |
| Frame AEAD | AES-256-GCM, 16-byte tag |
| Frame nonce | `0^3 \|\| u64(index) \|\| u8(type)` (Section 7.3) |
| Frame AAD | `u64(index) \|\| u8(type)` (Section 7.3) |
| Key identifier | `SHA-256(CANONICAL_SPKI(Q))` |
| Hash chain | SHA-256, 32-byte zero genesis (Section 8) |

---

## 7. Frames

### 7.1 Layout

Frames follow the header back to back. There is no padding and no frame count.

| Offset (in frame) | Size | Field | Value |
|---:|---:|---|---|
| 0 | 1 | `type` | `0x00` DATA or `0x01` FINAL |
| 1 | 4 | `ct_len` | `u32`, the length of `ct` |
| 5 | `ct_len` | `ct` | `AES-256-GCM-Encrypt(data_key, nonce(index, type), pt, aad(index, type))` |

`index` is the frame's zero-based position among all frames of the object, final
frame included. It is never written to the object: both sides derive it by
counting.

### 7.2 Frame types and lengths

| `type` | Name | Plaintext | `ct_len` |
|---|---|---|---|
| `0x00` | DATA | the next 1 to `frame_pt_max` bytes of the payload | `17 ≤ ct_len ≤ frame_pt_max + 16` |
| `0x01` | FINAL | the 49-byte trailer (Section 7.5) | exactly 65 |
| other | - | - | invalid: `malformed_frame` |

A writer MUST NOT emit an empty DATA frame. A reader MUST reject a DATA frame with
`ct_len < 17` as `malformed_frame`, even when the ciphertext would authenticate.

### 7.3 Nonce and associated data

```
nonce(index, type) = 00 00 00 || u64(index) || u8(type)        12 bytes
aad(index, type)   =             u64(index) || u8(type)         9 bytes
```

Both carry the frame's position and the final flag. The type is in the **nonce** as
well as in the AAD. That keeps a DATA frame and the FINAL frame at the same index on
different nonces, which the writer's truncation path relies on (Section 9.3).

Read as an [RFC5116] Section 3.2 nonce, this is a 3-byte zero Fixed field and a
9-byte Counter with value `256 * index + type`. The counter values a writer uses
(`0, 256, 512, ..., 256(n-1), 256n + 1`) strictly increase, and that section
permits skipped counter values.

### 7.4 Frame sequence

A well-formed object has this frame sequence:

1. `n ≥ 0` DATA frames at indexes `0, 1, ..., n-1`, then
2. exactly one FINAL frame at index `n`, which
3. ends exactly at the end of the object.

Bytes after the FINAL frame are `trailing_data`, and that includes a second FINAL
frame. A reader that reaches the end of the object without having read a FINAL
frame reports INCOMPLETE (Section 10.2).

The **payload** `P` is the concatenation of the DATA frame plaintexts in index
order. Frame boundaries carry no meaning. A record (Section 8), or a multi-byte
UTF-8 sequence, may span two or more frames. A reader MUST NOT decode or interpret a
frame's plaintext on its own.

### 7.5 Trailer (FINAL frame plaintext)

| Offset | Size | Field | Value |
|---:|---:|---|---|
| 0 | 1 | `status` | `0x00` COMPLETE, `0x01` TRUNCATED. Any other value is `malformed_trailer`. |
| 1 | 8 | `pt_len` | `u64`, `\|P\|` |
| 9 | 8 | `chain_count` | `u64`, the number of chain records in `P` (Section 8) |
| 17 | 32 | `chain_head` | the chain head over those records (Section 8) |

- **COMPLETE** means the writer sealed everything it captured for the session.
  `P` MUST then be empty or end with `0x0A`; a reader MUST reject a COMPLETE object
  whose `P` ends in any other byte as `trailer_mismatch`.
- **TRUNCATED** means the writer stopped capturing before the session ended
  (Section 9.3). The object covers a prefix of the session, and `P` may end in the
  middle of a record.

The trailer is inside the AEAD, so the writer's `content_digest` (Section 9.5)
commits to the status and the chain head as well as to the ciphertext.

### 7.6 Index arithmetic

`index` is a `u64`. Section 3 limits an object to fewer than 2^34 frames, so the
index cannot wrap. A reader MAY stop with `limit_exceeded` once the index passes
2^34. A well-formed object never reaches that, because the object-size check
(Section 10.3, step 1) comes first.

### 7.7 Nonce uniqueness and usage bounds

[RFC5116] Section 2.1 requires: "Each nonce provided to distinct invocations of the
Authenticated Encryption operation MUST be distinct, for any particular value of the
key". Section 5.1.1 explains why: reuse "undermines all of the authenticity and
integrity protection provided by that key". SLREC2 meets the requirement as follows.

- **Data key.** A writer performs exactly `n + 1` encryptions under one data key,
  with nonces `nonce(i, 0)` for `i` in `0..n-1` and `nonce(n, 1)`.
  - `nonce` is injective on `(index, type)`, and each pair is used at most once
    (Section 9.2, W4). So the nonces are pairwise distinct.
  - `n + 1 < 2^34`, far below the 2^64 index values, so the counter never wraps.
  - The data key is fresh per object. Two of `q` objects share a data key with
    probability at most `q^2 / 2^257`, so a nonce is never in practice reused
    across objects.
- **KEK.** Each KEK comes from a fresh ephemeral key and encrypts one message, the
  data key. Even a constant `wrap_nonce` could not repeat under one KEK. The random
  `wrap_nonce` costs nothing and keeps the wrap safe if two objects ever share
  an ephemeral key.
- **Confidentiality.** [AEAD-LIMITS] Section 6.2.1 bounds the confidentiality advantage
  against AES-GCM under one key as `CA <= ((s + q + 1)^2) / 2^129`. Here `s` is the
  number of 16-byte blocks of plaintext plus AAD, and `q` is the number of
  encryptions. Under `MAX_OBJECT_LEN = 2^38` the worst case is every DATA frame
  carrying one byte, which gives `q < 2^33.6` and `s < 2^34.6`, so `CA <= 2^-58.7`.
  At the Gateway's default 4 GiB budget with 16 KiB frames, the bound is about
  2^-73.
- **Integrity.** [AEAD-LIMITS] Section 6.2.2 gives `IA <= 2 * (v * (L + 1)) / 2^128`.
  With frames of at most 2^16 + 1 blocks plus one AAD block, even `v = 2^48` forgery
  attempts against one object leave `IA <= 2^-63`.
- **Per message.** A frame's plaintext is at most 2^20 bytes, far below `P_MAX`
  (`2^36 - 31` octets, [RFC5116] Section 5.1).

---

## 8. Hash chain

The hash chain commits to the payload record by record. The Control Plane stores its
head (`hash_chain_head`) and audit-chains it, without being able to decrypt the
object.

**Records.** Split `P` into maximal byte sequences that each end with LF (`0x0A`).
Each such sequence, LF included, is one record. If `P` does not end with LF, the
bytes after the last LF are a **partial record**. A partial record is not part of
the chain. It can occur only in a TRUNCATED or INCOMPLETE object.

**Chain.**

```
H_0 = 0^32
H_k = SHA-256(H_(k-1) || r_k)            for records r_1 .. r_m, in order
chain_count = m
chain_head  = H_m                         (= 0^32 when m = 0)
```

When displayed or sent to the Control Plane, the head is written as `"sha256:"`
followed by 64 lowercase hex digits. That is the `hash_chain_head` format in
`FinalizeRecordingRequest`.

Because records are LF-terminated and the payload format forbids LF inside a
record (Section 12.1), splitting at LF recovers exactly the records the writer
emitted. The chain is therefore a pure function of `P`. A reader recomputes it from
the decrypted payload, and a writer computes it from the bytes it has sealed
(Section 9.2, W6).

---

## 9. Writer

### 9.1 Inputs

- the customer key from `BeginRecording`;
- a `frame_pt_max`;
- a per-object byte budget `B`, with `MIN_OBJECT_LEN ≤ B ≤ MAX_OBJECT_LEN`;
- an append-only sink;
- a stream of payload records (Section 12).

### 9.2 Requirements

- **W1. Fresh secrets.** The writer MUST draw `data_key`, the ephemeral key pair
  and `wrap_nonce` from a CSPRNG, fresh for every object.
- **W2. Header first.** The writer MUST append the complete header before any
  frame. If it cannot append the header, there is no object, and the writer
  reports `FAILED` (Section 9.5).
- **W3. Budget reservation.** Before it seals DATA frame `n` with plaintext `p`, the
  writer MUST check that the frame and the final frame both still fit:

  ```
  |object so far| + 5 + |p| + 16 + FINAL_FRAME_LEN ≤ B
  ```

  If they do not fit, the writer MUST NOT seal `p`. It then either seals a shorter
  prefix of `p` that fits (MAY), or truncates (Section 9.3). With this
  reservation, the final frame always fits.
- **W4. One seal per position.** The writer MUST NOT seal two frames with the same
  `(index, type)`.
- **W5. Advance after append.** The DATA index advances only after a DATA frame has
  been appended in full. The FINAL frame's index MUST equal the number of DATA
  frames appended.
- **W6. Chain over sealed bytes.** The writer MUST compute `pt_len`, `chain_count`
  and `chain_head` over the DATA plaintext it has appended, and nothing else.
  Bytes that were buffered, or sealed but not appended, are not covered.
- **W7. One final frame.** The writer MUST finish every object it uploads with
  exactly one FINAL frame, and MUST NOT append anything after it.
- **W8. Unknown sink state.** If an append may have written part of a frame, or the
  writer otherwise cannot establish that the sink holds exactly `header || frames
  0..n-1`, the object is unusable. The writer MUST NOT upload it and MUST report
  `FAILED`.
- **W9. Erase secrets.** The writer SHOULD zeroize buffered plaintext that it
  discards, and MUST erase key material as Section 6.3 requires.

### 9.3 Truncation

The writer truncates when:

- a DATA frame does not fit the budget (W3);
- the sink refuses an append and the writer knows the sink is unchanged;
- capture of the session fails in any other way while the sink remains intact.

To truncate, the writer:

1. stops sealing DATA frames;
2. discards, and SHOULD zeroize, all buffered plaintext and all later input;
3. leaves `pt_len`, `chain_count` and `chain_head` covering exactly the frames
   already appended (W6);
4. at session end, seals the FINAL frame with `status = TRUNCATED` at index `n`,
   the number of DATA frames appended.

If a DATA frame was sealed at index `n` but never appended, its ciphertext MUST be
discarded and never written anywhere. The FINAL frame then reuses index `n` with
type FINAL. It does not share a nonce with the discarded frame (Section 7.3), so W4
holds and no index is skipped.

The result is a well-formed, verifiable object. Truncation never produces an
out-of-sequence index.

Note: in strict recording mode the Gateway tears the session down on capture
failure. In non-strict mode the session continues unrecorded. Either way the object
is TRUNCATED. The trailer records that the object covers a prefix of the session,
not why capture stopped. The Gateway logs the reason, and the Control Plane audits
the outcome.

### 9.4 Writer algorithm

```
open(customer_key, frame_pt_max, B, sink):
    require customer_key.algorithm == KEY_SEAL_ALGORITHM_ECIES_P256_HKDF_SHA256_AES256GCM
    Q = decode P-256 point from customer_key.public_key;  require Q valid   # Section 4.1
    require 1 <= frame_pt_max <= 2^20
    require MIN_OBJECT_LEN <= B <= MAX_OBJECT_LEN
    kid      = SHA-256(CANONICAL_SPKI(Q))
    data_key = CSPRNG(32)
    (e, E)   = fresh P-256 key pair;  eph_pub = 04 || X(E) || Y(E)
    Z        = x(e * Q) as 32 bytes;  abort if e*Q is the point at infinity
    KEK      = HKDF-SHA256("", Z, "SessionLayer/recording/SLREC2/kek" || eph_pub || kid, 32)
    wrap_nonce = CSPRNG(12)
    prefix   = "SLREC2" || 01 || 00 || u32(frame_pt_max) || kid
               || u16(65) || eph_pub || wrap_nonce || u16(48)          # 125 bytes
    wrapped  = AES-256-GCM-Encrypt(KEK, wrap_nonce, data_key,
                                   "SessionLayer/recording/SLREC2/wrap" || prefix)
    erase e, Z, KEK
    sink.append(prefix || wrapped)       # on failure: no object, report FAILED
    n = 0; written = 173; pt_len = 0; pending = ""
    status = COMPLETE; stopped = false; abandoned = false
    chain = (H = 0^32, m = 0, record_in_progress = none)

push(record):                            # record = one payload line, LF-terminated
    if stopped: erase record; return
    pending = pending || record
    while |pending| >= frame_pt_max and not stopped:
        seal_data(take(pending, frame_pt_max))

capture_failed():                        # any non-budget capture failure, sink intact
    truncate()

seal_data(p):
    if written + 5 + |p| + 16 + 70 > B:
        truncate(); return               # MAY instead seal a shorter prefix that fits
    c = AES-256-GCM-Encrypt(data_key, nonce(n, 0x00), p, aad(n, 0x00))
    r = sink.append(00 || u32(|c|) || c)
    if r == REFUSED_UNCHANGED: discard c; truncate(); return
    if r == FAILED_UNKNOWN:    abandon(); return        # W8: report FAILED, no upload
    written += 5 + |c|;  n += 1
    pt_len += |p|;  chain_absorb(p)      # extends H once per LF in p

truncate():
    stopped = true; status = TRUNCATED; erase pending

abandon():                               # W8
    abandoned = true;  stopped = true;  erase pending, data_key
    # the object is never uploaded; finish() reports FAILED with empty values (9.5)

finish():                                # at session end
    if abandoned: return FAILED
    while pending != "" and not stopped:
        seal_data(take(pending, min(|pending|, frame_pt_max)))
    trailer = u8(status) || u64(pt_len) || u64(chain.m) || chain.H
    c = AES-256-GCM-Encrypt(data_key, nonce(n, 0x01), trailer, aad(n, 0x01))
    if sink.append(01 || u32(65) || c) fails: abandon(); return FAILED     # W8
    erase data_key
    return status, chain.H, SHA-256(object), |object|     # then upload, then 9.5
```

`chain_absorb` keeps a running SHA-256 seeded with `H` for the record in progress.
It finalizes the record at each LF, updates `H` and increments `m`. A partial record
at the end of `P` is left out, as Section 8 requires.

### 9.5 Reporting to the Control Plane

After it uploads the object, the writer calls `FinalizeRecording` with these values:

| `FinalizeRecordingRequest` field | Value |
|---|---|
| `status` | `RECORDING_STATUS_FINALIZED` if the trailer says COMPLETE; `RECORDING_STATUS_TRUNCATED` if it says TRUNCATED; `RECORDING_STATUS_FAILED` if there is no well-formed object (W2, W8) or the upload did not succeed |
| `hash_chain_head` | `"sha256:" \|\| hex(trailer.chain_head)` |
| `content_digest` | `"sha256:" \|\| hex(SHA-256(object))`, over the exact bytes uploaded |
| `byte_len` | `\|object\|` |

For `FAILED` there are two cases:

- **The upload did not succeed but a well-formed object existed.** The writer
  SHOULD still report that object's `content_digest`, `byte_len` and
  `hash_chain_head`. A PUT whose response was lost may still have stored the
  object, and the digest lets a reader verify it later.
- **There is no well-formed object.** The writer MUST leave all three empty or zero.

### 9.6 Configuration bounds

A writer MUST reject at configuration load, not at first use:

- a `frame_pt_max` outside `[1, 1 048 576]`;
- a budget below `MIN_OBJECT_LEN` or above `MAX_OBJECT_LEN`.

Note: the Gateway defaults are `frame_pt_max = 16 384` and a 4 GiB budget
(`max_object_bytes`).

---

## 10. Reader

### 10.1 Inputs

- the object bytes;
- a **keyring** of customer private keys, each indexed by its `kid`, which the
  reader computes from the key's public half with Section 4.2;
- optionally, the Control Plane **record** for the recording: `status`, `byte_len`,
  `content_digest`, `hash_chain_head`.

### 10.2 Outcomes

A reader produces two independent verdicts.

**Structure** is exactly one of:

| Structure | Meaning |
|---|---|
| `COMPLETE` | A valid FINAL frame with status COMPLETE; every check in 10.3 passed |
| `TRUNCATED` | A valid FINAL frame with status TRUNCATED; every check passed. The writer declared that capture stopped early. |
| `INCOMPLETE` | Every complete frame in the object authenticated, but the object ends without a FINAL frame. The reason is `missing_final` (it ends on a frame boundary) or `partial_frame` (it ends inside a frame). The object lost its tail after the writer, or the writer never closed it. |
| `INVALID(code)` | A check failed. `code` comes from Section 11. |

**Authenticity** is exactly one of:

| Authenticity | Meaning |
|---|---|
| `ANCHORED` | A Control Plane record was supplied, and the object matches its `byte_len` and `content_digest`. Where the record and the trailer can both be compared, they also agree on status and chain head (10.3, step 6). |
| `UNANCHORED` | No Control Plane record was supplied. The object may be genuine or may be a forgery by any holder of the public key (Section 15). |
| `MISMATCH(field)` | A record was supplied and disagrees on `byte_len`, `content_digest`, `status` or `hash_chain_head`. |

A reader MUST report both verdicts. When an object fails several checks, the
structure verdict is the first failure in the order of Section 10.3. That makes the
outcome deterministic, which the shared test vectors (Section 16) rely on.

### 10.3 Reader algorithm

The order of the checks is normative.

```
read(object, keyring, record = none):

  # 0. Anchor (independent of structure; computed over the exact bytes held)
  if record is none:                                   auth = UNANCHORED
  elif |object| != record.byte_len:                    auth = MISMATCH(byte_len)
  elif "sha256:"||hex(SHA-256(object)) != record.content_digest:
                                                       auth = MISMATCH(content_digest)
  else:                                                auth = ANCHORED

  # 1. Size and magic
  if |object| > MAX_OBJECT_LEN:                        return INVALID(limit_exceeded), auth
  if |object| < 6 or object[0..6) != "SLREC2":         return INVALID(unsupported_format), auth

  # 2. Common header
  if |object| < 8:                                     return INVALID(malformed_header), auth
  if object[6] != 0x01:                                return INVALID(unsupported_alg), auth
  if object[7] != 0x00:                                return INVALID(unsupported_flags), auth
  if |object| < 173:                                   return INVALID(malformed_header), auth
  F = u32(object[8..12));  if F < 1 or F > 2^20:       return INVALID(malformed_header), auth
  kid = object[12..44)

  # 3. Key block
  if u16(object[44..46)) != 65 or object[46] != 0x04 or u16(object[123..125)) != 48:
                                                       return INVALID(malformed_header), auth
  E = decode point object[46..111);  if E fails the validation of Section 6.1:
                                                       return INVALID(malformed_header), auth

  # 4. Key selection and unwrap
  d = keyring[kid];  if absent:                        return INVALID(unknown_key), auth
  Z = x(d * E) as 32 bytes
  KEK = HKDF-SHA256("", Z, "SessionLayer/recording/SLREC2/kek" || object[46..111) || kid, 32)
  data_key = AES-256-GCM-Decrypt(KEK, object[111..123), object[125..173),
                                 "SessionLayer/recording/SLREC2/wrap" || object[0..125))
  if decryption failed:                                return INVALID(header_auth_failed), auth

  # 5. Frames
  pos = 173;  i = 0;  P = ""
  loop:
    if pos == |object|:                                return INCOMPLETE(missing_final, P), auth
    if |object| - pos < 5:                             return INCOMPLETE(partial_frame, P), auth
    t = object[pos];  L = u32(object[pos+1 .. pos+5))
    if   t == 0x00: if L < 17 or L > F + 16:           return INVALID(malformed_frame, i), auth
    elif t == 0x01: if L != 65:                        return INVALID(malformed_frame, i), auth
    else:                                              return INVALID(malformed_frame, i), auth
    if |object| - pos - 5 < L:                         return INCOMPLETE(partial_frame, P), auth
    pt = AES-256-GCM-Decrypt(data_key, nonce(i, t), object[pos+5 .. pos+5+L), aad(i, t))
    if decryption failed:                              return INVALID(frame_auth_failed, i), auth
    pos = pos + 5 + L
    if t == 0x00:  P = P || pt;  i = i + 1;  continue

    # FINAL frame at index i
    if pos != |object|:                                return INVALID(trailing_data, i), auth
    status = pt[0];  pt_len = u64(pt[1..9));  count = u64(pt[9..17));  head = pt[17..49)
    if status not in {0x00, 0x01}:                     return INVALID(malformed_trailer), auth
    if pt_len != |P|:                                  return INVALID(trailer_mismatch), auth
    if status == 0x00 and |P| > 0 and last byte of P != 0x0A:
                                                       return INVALID(trailer_mismatch), auth
    (m, H) = chain(P)                                  # Section 8
    if m != count or H != head:                        return INVALID(chain_mismatch), auth

    # 6. Record consistency (only when the digest matched)
    if auth == ANCHORED:
      if record.status == "finalized" and status != 0x00:  auth = MISMATCH(status)
      elif record.status == "truncated" and status != 0x01: auth = MISMATCH(status)
      elif record.status not in {"finalized", "truncated", "failed"}: auth = MISMATCH(status)
      elif record.hash_chain_head != "sha256:"||hex(H):     auth = MISMATCH(hash_chain_head)
    return (COMPLETE if status == 0x00 else TRUNCATED, P), auth
```

Notes on the algorithm:

- **Bounds before reading.** `ct_len` is checked against its type's bounds before
  the reader compares it with the bytes remaining. A huge `ct_len` is therefore
  `malformed_frame`, never INCOMPLETE, and a reader never allocates more than
  `frame_pt_max + 16` bytes for one frame.
- **Status `failed`.** A record with status `failed` whose digest still matches
  means the writer could not confirm its upload, but the object that landed is the
  one it reported (Section 9.5). The anchor holds. Readers SHOULD say the Control
  Plane recorded the upload as failed.
- **Releasing plaintext.** A reader MUST NOT release the plaintext of a frame that
  failed authentication. It MUST NOT treat a frame as final unless its type byte is
  `0x01` and it authenticated as such.

### 10.4 Key selection

A reader MUST select the private key whose `kid` equals the header `kid`. If it holds
no such key, it MUST report `unknown_key` without performing an ECDH or an AEAD
operation with any key it holds. A reader MUST NOT try several keys against one
object, or fall back to other keys after a failure. AES-GCM is not key-committing
(Section 15.3), and an object built to decrypt validly under more than one key is
harmless only if readers never try more than one.

A reader SHOULD display the `kid` in lowercase hex in an `unknown_key` error, so an
operator can match it against the Control Plane's `fingerprintSha256` for the
customer key.

### 10.5 Presentation

| Structure | Authenticity | A reader... |
|---|---|---|
| COMPLETE | ANCHORED | MAY present the payload as the recording. |
| TRUNCATED | ANCHORED | MAY present the payload as the recording. MUST show that capture stopped before the session ended. |
| COMPLETE or TRUNCATED | UNANCHORED | MAY present the payload. MUST state that its authenticity was not checked against the Control Plane. MUST NOT label it verified. |
| INCOMPLETE | UNANCHORED or ANCHORED | MUST NOT present it as a complete recording. MAY present the authenticated prefix, labelled INCOMPLETE. MUST ignore a trailing partial record. |
| any | MISMATCH | MUST NOT present the payload as the recording. MAY expose the decrypted content in a separate forensic view, labelled as not matching the Control Plane record. |
| INVALID | any | MUST NOT present the payload as the recording. MAY expose the plaintext of the frames that authenticated before the failure in a forensic view, labelled with the error code. |

A command-line reader MUST exit with status 0 only for COMPLETE with ANCHORED or
UNANCHORED. For UNANCHORED it MUST write a warning to standard error that the
digest was not checked. It SHOULD accept the Control Plane values (at least
`content_digest` and `byte_len`) as arguments.

It is RECOMMENDED that a command-line reader use these distinct exit statuses:

| Exit status | Outcome |
|---:|---|
| 3 | TRUNCATED |
| 4 | INCOMPLETE |
| 5 | MISMATCH |
| 6 | `unsupported_*` |
| 7 | `unknown_key` |
| 1 | any other INVALID |

### 10.6 Streaming readers

A reader that decrypts frame by frame without holding the whole object (for
example, to play a long recording in bounded memory):

- MAY release each DATA frame's plaintext once that frame authenticates;
- MUST NOT report COMPLETE, TRUNCATED or ANCHORED until it has processed the final
  frame and compared the digest over the complete byte stream;
- if the stream ends without a FINAL frame, MUST then report INCOMPLETE;
- if the digest check fails at the end, MUST then report MISMATCH, even though it
  has already shown content.

### 10.7 Resource limits

A reader MAY impose local limits below the format limits, for example on object
size, payload size or record length. Exceeding a local limit MUST be reported as
`limit_exceeded`, never as a format or integrity error. When a Control Plane record
is available, a reader SHOULD check `byte_len` before it downloads or decrypts, and
the digest before it decrypts, so that a forged or corrupted object costs a hash
and not a decryption.

---

## 11. Error taxonomy

The codes are stable identifiers. Implementations MAY localise their messages, but
MUST expose the code to tests and logs.

| Code | Class | Raised when | Usually means |
|---|---|---|---|
| `unsupported_format` | unsupported | The object is shorter than 6 bytes, or its magic is not `"SLREC2"` | A pre-1.0 `SLREC1` object (the reader SHOULD name it), a future format, or not a recording |
| `unsupported_alg` | unsupported | `alg != 0x01` | A newer format revision; the reader needs an upgrade |
| `unsupported_flags` | unsupported | `flags != 0x00` | A newer format revision; the reader needs an upgrade |
| `malformed_header` | malformed | Header shorter than 173 bytes; `frame_pt_max` out of range; `eph_len != 65`; `eph_pub` not uncompressed or not a valid point; `wrap_len != 48` | Corruption or a broken writer |
| `unknown_key` | key | No held key has the object's `kid` | The reader lacks the right customer key (for example after a rotation) |
| `header_auth_failed` | integrity | The key unwrap fails | A header byte, the ephemeral key or the wrapped key was altered |
| `malformed_frame` | malformed | Unknown `type`; `ct_len` outside its type's bounds; an empty DATA frame | Corruption, tampering or a broken writer |
| `frame_auth_failed` | integrity | A frame fails AEAD decryption. The index is reported. | Tampering, reordering, splicing, a skipped index, or corruption |
| `trailing_data` | malformed | Bytes after the FINAL frame | An appended frame, a second FINAL, or concatenated objects |
| `malformed_trailer` | malformed | The trailer `status` is not 0 or 1 | A broken writer, or a forgery by a key holder |
| `trailer_mismatch` | integrity | `pt_len != \|P\|`; or COMPLETE with `P` not ending in LF | A broken writer, or a forgery by a key holder |
| `chain_mismatch` | integrity | The recomputed `chain_count` or `chain_head` differs from the trailer | A broken writer, or a forgery by a key holder |
| `limit_exceeded` | limit | The object exceeds `MAX_OBJECT_LEN` or a local reader limit | Not a format error |

Structure verdicts that are not errors: `INCOMPLETE(missing_final)` and
`INCOMPLETE(partial_frame)`.

Authenticity verdicts that are errors: `MISMATCH(byte_len)`,
`MISMATCH(content_digest)`, `MISMATCH(status)` and `MISMATCH(hash_chain_head)`.

The `unsupported` class never by itself implies tampering. A reader MUST NOT
describe an `unsupported_*` object as tampered or corrupt.

---

## 12. Payload: the asciicast v2 profile

The payload `P` is an asciicast v2 recording [ASCIICAST2] restricted by the rules
below. Section 12.1 and the member and type definitions in 12.2 and 12.3 are
normative. Section 12.4, how the Gateway maps SSH channel activity to events, is
informative.

The payload evolves additively, independently of the container. New event codes,
marker types and members may be added without a new magic. Readers MUST ignore
what they do not recognise, as the rules below say.

### 12.1 Records

- **R1.** `P` is UTF-8 [RFC3629] with no byte-order mark. It is a sequence of
  records. Each record is one JSON text [RFC8259] followed by exactly one LF
  (`0x0A`).
- **R2.** A record MUST NOT contain LF anywhere except its terminator. JSON strings
  escape LF, so this forbids only insignificant whitespace that contains LF. A
  writer MUST serialise each record on a single line.
- **R3.** The first record is the **header**, a JSON object with:
  - `"version"`: integer, MUST be 2;
  - `"width"`, `"height"`: integers ≥ 1, the terminal columns and rows at the start;
  - `"timestamp"`: integer, Unix time in seconds at which capture began.

  Other members MAY be present. Readers MUST ignore unknown members and MUST NOT
  depend on member order.
- **R4.** Every later record is an **event**, a JSON array of exactly three
  elements `[time, code, data]`:
  - `time` is a JSON number ≥ 0, the seconds elapsed since capture began. It MUST
    NOT decrease from one event to the next. Integer, fraction and exponent forms
    are all valid JSON numbers, and readers MUST accept each.
  - `code` is a JSON string.
  - `data` is a JSON string whose meaning depends on `code` (12.2).
- **R5.** A COMPLETE payload contains at least the header record. A TRUNCATED or
  INCOMPLETE payload may be empty, and may end in a partial record that readers
  MUST ignore (Section 8).
- **R6.** Writers MUST escape what [RFC8259] requires: quotation mark, reverse
  solidus and U+0000 to U+001F. They MAY leave other code points unescaped. Readers
  MUST accept any valid JSON string.

  Note: [ASCIICAST2] asks for "any non-printable Unicode codepoints encoded as
  \uXXXX". This profile requires only JSON validity.
- **R7.** A reader MUST ignore an event whose `code` it does not recognise. This
  matches [ASCIICAST2]: "A tool which interprets the event stream ... should ignore
  (or pass through) event codes it doesn't understand".
- **R8.** R1 to R6 bind writers. A reader that interprets the payload (a player)
  may find a record that is not valid UTF-8 JSON, or that lacks the shape R3 or R4
  requires. It MUST NOT treat that payload as conforming. It SHOULD show where the
  bad record is and go on with the next record. The container verdict of Section 10
  does not change: the bytes are authentic even when the payload is malformed.

### 12.2 Event codes

| `code` | `data` | Meaning |
|---|---|---|
| `"o"` | string | Output: bytes the target node sent on a terminal channel, as text. |
| `"i"` | string | Input: bytes the client sent on a terminal channel, as text. The exec command line also appears as an `"i"` event (12.4). |
| `"r"` | string `"<cols>x<rows>"` | Resize. `cols` and `rows` are decimal integers with no sign and no leading zeros. |
| `"m"` | string holding a JSON object | Marker: a structured audit fact (12.3). |

### 12.3 Marker objects

The `data` of an `"m"` event is a string whose content is a JSON text of an object
with a string member `"type"`. Generic asciicast players show it as a marker label.
Readers that understand markers parse it. They MUST ignore unknown `type` values and
unknown members, and MUST accept values outside the vocabularies listed below.

**`"file-transfer"`.** One SFTP or SCP file operation. This is metadata only;
file content is never placed in a marker.

| Member | JSON type | Values |
|---|---|---|
| `type` | string | `"file-transfer"` |
| `operation` | string | SFTP: `open`, `opendir`, `read`, `write`, `remove`, `mkdir`, `rmdir`, `setstat`, `rename`, `audit_incomplete`. SCP: `put`, `get`. |
| `path` | string | The path as the client sent it. For `rename`, `"<old> -> <new>"`. Empty for `audit_incomplete`. |
| `direction` | string | `"upload"` (client to node), `"download"` (node to client), or `""` for metadata operations |
| `size` | integer ≥ 0 | Bytes transferred. 0 for metadata operations. |
| `sha256` | string | `"sha256:"` + 64 lowercase hex digits over the transferred bytes; `"order-uncertain"`; or `""` |

The `sha256` value has three cases:

- `"sha256:" + hex` is the digest over the transferred bytes. For a metadata
  operation it is the digest of the empty string.
- `"order-uncertain"` means the transfer was not observed as one ascending,
  contiguous run of offsets, so a streaming digest would not equal the file's
  digest.
- `""` appears only with `audit_incomplete`.

**`"port_forward.opened"` and `"x11_forward.opened"`.** A forwarded channel opened.

| Member | JSON type | Values |
|---|---|---|
| `type` | string | `"port_forward.opened"` or `"x11_forward.opened"` |
| `direction` | string | `"local"`, `"remote"`, `"x11"` |
| `capability` | string | `"port_forward_local"`, `"port_forward_remote"`, `"x11"` |
| `target` | string | A display string naming the forwarded endpoint (12.4) |

**`"port_forward.closed"` and `"x11_forward.closed"`.** The same members, with
`type` ending in `.closed`, plus:

| Member | JSON type | Values |
|---|---|---|
| `bytes_in` | integer ≥ 0 | Bytes forwarded from client to node |
| `bytes_out` | integer ≥ 0 | Bytes forwarded from node to client |
| `duration_secs` | number ≥ 0 | Seconds the channel was open |

Forwarded bytes themselves are never recorded.

### 12.4 How the Gateway produces events (informative)

- **One stream per SSH connection.** All channels of the connection write into
  one payload. Events from concurrent channels interleave in time order. They
  carry no channel identifier.
- **Header.** The header is written when the first channel opens. `width` and
  `height` come from that channel's pty request. They are 80 and 24 when the first
  channel is not a terminal or requested no size, and when no channel ever opened
  (the header is then written at finalization). `timestamp` and the zero point of
  `time` are both taken when capture starts, just after `BeginRecording`.
- **Shell, exec and non-SFTP subsystems** are terminal channels:
  - Data from the node becomes `"o"`. That includes extended data (stderr), which
    is merged into the same output stream.
  - Data from the client becomes `"i"`.
  - For an exec channel, the command line is recorded as one `"i"` event when the
    channel opens.
  - Window-change requests become `"r"`. A later channel's initial pty size is not
    recorded.
- **Text decoding.** Channel bytes are decoded as UTF-8 incrementally. A sequence
  split across reads is carried over to the next read. Invalid sequences become
  U+FFFD, and an incomplete sequence left at channel close is flushed lossily.
  Recorded text is therefore not byte-exact for binary output.
- **SFTP subsystem channels** produce no `"o"` or `"i"` events. The SFTP stream is
  decoded, and each operation becomes a `file-transfer` marker. A read or write is
  reported once, when its handle closes, with the cumulative size and digest. A
  stream the decoder cannot follow produces one `audit_incomplete` marker.
- **SCP over exec** is recorded twice, on purpose: as a terminal channel (the
  command, plus the SCP protocol stream rendered as text, file bytes included) and
  as `file-transfer` markers (`put`/`get`). The command string therefore cannot
  suppress content capture.
- **Port forwarding and X11** channels produce only `opened` and `closed` markers.
  `target` has control characters removed and is at most 256 characters:
  - local forward: `"host:port"`;
  - remote forward: `"addr:port (from oaddr:oport)"`;
  - X11: `"x11 (from addr:port)"`.
- **Sensitive content.** `"i"` events contain every keystroke, including passwords
  typed at prompts that do not echo. The payload is as sensitive as the session.

The same file-transfer and tunnel facts also reach the Control Plane as metadata,
through `FinalizeRecordingRequest.sftp_audit` and `tunnel_audit`. The markers are
the copy committed to by the hash chain and by the customer-key encryption.

---

## 13. Integration with the Control Plane

- **What the Control Plane records.** At `FinalizeRecording` it stores `status`,
  `hash_chain_head`, `content_digest` and `byte_len` write-once on the recording's
  metadata row. It also writes them into the `recording.finalize` audit event.
  These values are the anchor of Section 10.
- **What readers can get today.** A reader that works through the REST API gets
  `status`, `sizeBytes` and `hashChainHead` from `RecordingResource`. That resource
  does not carry the content digest. The value is in the `content_digest` detail of
  the `recording.finalize` audit event, which `audit:read` can see. An additive
  OpenAPI change that adds `contentDigest` and `kid` to `RecordingResource` is
  needed before every reader can anchor without audit access. It is outside this
  document.
- **Naming.** The container is identified by its magic. Metadata that names the
  container SHOULD use the tag `slrec2`. The existing `format` value
  (`asciicast-v2`) names the payload (Section 12), not the container.
- **Customer key.** A Control Plane accepts only canonical customer keys
  (Section 4.4), so the key it returns at `BeginRecording` is canonical, and its
  `fingerprintSha256` equals `kid`. It SHOULD record that `kid` on the recording.
  The description of `setRecordingCustomerKey` in the OpenAPI contract should
  state the canonical-form requirement. That too is a separate change.

---

## 14. Versioning and compatibility

- **No negotiation.** SLREC2 is a stored format, not a runtime protocol. Writers
  and readers never negotiate. A reader dispatches on the magic. The `major.minor`
  N-1 window of `VERSIONING.md` does not apply.
- **SLREC1 is unsupported.** `SLREC1` is the pre-1.0 format. No installation holds
  SLREC1 objects that need to be read. A 1.0 reader MUST reject SLREC1 as
  `unsupported_format`, and SHOULD say that it is the pre-1.0 format. A 1.0 writer
  MUST NOT write it.
- **Freeze.** Once a released Gateway writes SLREC2, the following MUST NOT change
  for objects with magic `"SLREC2"`, `alg = 0x01` and `flags = 0x00`:
  - any byte layout;
  - any cryptographic parameter or label;
  - any limit in Section 3;
  - any reader rule in Section 10.

  A change of that kind takes a new magic (`"SLREC3"`, and so on). A magic is never
  reused with a different meaning.
- **Extension inside SLREC2.** A revision of this document may assign a new `alg`
  value (with its own key block after offset 44) or a `flags` bit. Readers that
  predate the revision reject such objects as `unsupported_alg` or
  `unsupported_flags`, which is the intended failure. The common header (offsets
  0-43) never changes, so those readers can still report the `kid` and the required
  upgrade. Before any Gateway writes a new codepoint, the readers that must open
  those objects need to support it.
- **Reader retention.** Recordings outlive releases. A reader release (the
  Dashboard, or the export decryptor) MUST keep reading SLREC2, in every `alg` and
  `flags` combination it ever supported, for as long as any SLREC2 object can still
  be within retention. Dropping support is a breaking change to every archive.
- **Payload evolution.** The payload changes additively under the rules of Section
  12 (R3, R7, 12.3) without a container change. A payload change that existing
  readers would misinterpret, as opposed to ignore, needs a new payload `version`
  and, with it, a new magic.

---

## 15. Security considerations

### 15.1 Adversaries

The following adversaries are considered:

- **Storage or transport adversary.** It can read, delete, truncate, reorder or
  rewrite object bytes at rest or in transit. WORM storage limits this, but it
  cannot rule out a new object version or a misconfigured bucket.
- **Public-key holder.** It knows the customer public key, which is not secret, and
  can submit objects to readers.
- **Malicious writer.** A compromised Gateway already sees the plaintext of the
  sessions it brokers. It can be prevented only from making readers disagree about
  what it wrote.
- **Customer-key holder.** It can decrypt everything sealed to its key and can
  re-encrypt anything. It is trusted for confidentiality, not for authenticity.
- **Control Plane compromise.** The Control Plane holds the anchors but not the
  keys.

### 15.2 Threat table

| Threat | Adversary | Mechanism | Reader outcome | Residual risk |
|---|---|---|---|---|
| **Tail truncation** at a frame boundary | storage | Only a holder of the data key (the writer, or the customer-key holder) can produce a FINAL frame, and it must be last | `INCOMPLETE(missing_final)`; with a record, `MISMATCH(byte_len)` | Without a record, the prefix is authentic relative to its own header only |
| **Truncation inside a frame** | storage | The partial frame cannot authenticate | `INCOMPLETE(partial_frame)`; with a record, `MISMATCH` | As above |
| **Writer-side truncation** (budget, capture failure) | none (an operational event) | Authenticated `status = TRUNCATED`, and the record says `truncated` | `TRUNCATED`, `ANCHORED` | Session activity after the stop is not recorded. That is visible, not silent. |
| **Reordering, duplication, deletion or skipped index** of frames | storage | `index` is in both the nonce and the AAD (7.3) | `frame_auth_failed` at the first displaced frame | None |
| **Splicing** frames from another object | storage | Each object has its own `data_key` | `frame_auth_failed` | None |
| **Forging or stripping the final flag** | storage | `type` is in the nonce and AAD, and lengths are bounded per type | `frame_auth_failed` or `malformed_frame`; `trailing_data` after a FINAL | None |
| **Header tampering or downgrade**: flags, `frame_pt_max`, `kid`, `eph_pub`, `wrap_nonce` | storage | `wrap_aad` covers `header[0..125)`. `kid` and `eph_pub` are also in the KEK info. | `header_auth_failed`. An unknown `alg` or non-zero `flags` is rejected earlier as `unsupported_*`. | None |
| **Forgery with the public key**: a well-formed object that decrypts cleanly | public-key holder | None in the format. ECIES has no sender authentication. The anchor is the Control Plane's write-once, audit-chained `content_digest`. | With a record, `MISMATCH(content_digest)` (or `byte_len`). Without one, structurally valid but `UNANCHORED`. | Offline holders without the record cannot tell a forgery from a genuine object. Section 10.5 forbids calling it verified. |
| **Substitution or replay** of another genuine recording | storage | The digest is per recording | `MISMATCH(content_digest)` | None with a record |
| **Key mix-up**: wrong customer key, rotation | operational | `kid` selects the key before any cryptography. `kid` is bound into the KEK info and the wrap AAD. | `unknown_key`. An edited `kid` gives `header_auth_failed`. | None |
| **Multi-key ambiguity** (AES-GCM is not key-committing) | malicious writer | Exactly one key per object (10.4); no trial decryption | One deterministic result per reader | See 15.3 |
| **Nonce reuse** | writer bug | Nonce derived from `(index, type)`, each used once (W4, W5). Fresh `data_key` per object. The KEK is single-use. | n/a (writer property). Bound in 7.7. | A CSPRNG failure (15.4) |
| **Invalid-curve input** against the reader's private key | public-key holder | Partial public-key validation of `eph_pub` (6.1); uncompressed form only; cofactor 1 | `malformed_header` | None |
| **Reader resource exhaustion** | public-key holder | `ct_len` bounded per type before allocation; `MAX_OBJECT_LEN`; digest checked before decryption | `malformed_frame`, `limit_exceeded`, `MISMATCH` | Payload parsing limits are local (10.7) |
| **Escape-sequence injection on replay** | the node's user, SFTP or forwarding client | Out of scope of the container: recorded `"o"` text is untrusted terminal output, and marker strings are client-supplied | n/a | 15.6 |

### 15.3 Key commitment

[RFC9180] Section 9.5 notes that "HPKE uses AEAD schemes that are not
key-committing", which enables partitioning-oracle attacks [LGR20]. The same is true
of AES-GCM here.

A party that knows two keys can build an AES-GCM ciphertext that authenticates
under both. A malicious writer knows every KEK it derives and every data key it
draws, and it already chooses the plaintext. What commitment would add is narrower:
it would stop one object from opening to different content for holders of different
customer keys. That happens only if a reader tries more than one key. SLREC2 rules
it out by having readers select exactly one key by `kid` and never trial-decrypt
(10.4).

`kid` is in the wrap AAD and in the KEK info. A reader holding key B therefore
rejects an object labelled for key A (`unknown_key`), and an object relabelled with
B's `kid` fails the unwrap (`header_auth_failed`).

This version defines no commitment value.

### 15.4 Randomness

Confidentiality rests on the CSPRNG behind `data_key`, the ephemeral scalar and
`wrap_nonce`. A repeated `data_key` across two objects repeats every frame nonce
under that key. A repeated ephemeral key with the same recipient repeats the KEK.
The format cannot detect either, which is why W1 requires a CSPRNG.

### 15.5 Long-term confidentiality

Objects are kept for years, and P-256 ECDH is not secure against a
cryptographically relevant quantum computer. An adversary who copies objects today
could recover data keys later from `eph_pub` and the customer public key. AES-256
and SHA-256 keep adequate margins.

The migration path is a new `alg` with a hybrid or post-quantum key block
(Section 14). Readers must gain support before any Gateway writes it. Losing the
customer private key exposes every recording sealed to it, because there is no
forward secrecy with respect to the recipient key. Rotation limits the exposure to
the recordings sealed under the old key.

### 15.6 Replaying untrusted content

`"o"` data is whatever the node printed, including terminal control and escape
sequences. Some escape sequences act on the viewer's terminal: setting the title,
writing the clipboard, reporting the cursor position. Marker strings (`path`,
`target`) are chosen by clients.

- Players MUST render recorded output inside a terminal emulator that does not pass
  control sequences to the viewer's own terminal, or to the host system.
- Command-line tools that print recorded text to a terminal SHOULD neutralise
  control characters, or require an explicit option to emit them raw.
- Marker strings MUST be escaped for the context they are displayed in.

### 15.7 Metadata

The object's length tracks the payload's length, and therefore the volume of
session activity. The format does not pad. Anyone who can list the object store, and
the Control Plane (`byte_len`), learns approximate session volume. The writer seals
frames when its buffer fills rather than on a timer, so frame boundaries reveal no
timing. A future writer that flushes on a timer would reveal activity timing to an
observer of its upload stream.

### 15.8 Control Plane trust

The anchor is only as trustworthy as the Control Plane that serves it. The
recording row is write-once, and the finalize event is in the audit hash chain, so
changing an anchor after the fact requires rewriting the audit chain. A compromised
Control Plane that serves readers a forged digest at read time is outside what the
container can defend against.

---

## 16. Test vectors

The vectors pin the format across the three readers (the Gateway's own reader, the
Dashboard and the export decryptor) and the writer. They are **generated, never
hand-authored**: a subtly wrong vector is a worse oracle than none. The Gateway's
writer generates them, with randomness injected through a test-only constructor.
Mutations and key-holder re-encryptions are applied afterwards by the generator.

### 16.1 Files

```
contracts/recording/vectors/slrec2-vectors.json     the manifest
contracts/recording/vectors/objects/<name>.slrec    large objects, referenced by path
```

### 16.2 Manifest format

The manifest is a JSON object [RFC8259]:

```json
{
  "schema": "sessionlayer.recording.slrec2.vectors/v1",
  "note": "Generated; do not hand-edit. See contracts/recording/slrec-v2.md Section 16.",
  "generator": "<implementation and version that produced the file>",
  "keys": {
    "<key name>": {
      "private_pkcs8_der_hex": "<hex, absent for public-only entries>",
      "public_spki_der_hex": "<hex, the encoding under test; canonical unless the name says otherwise>",
      "kid_hex": "<64 hex>"
    }
  },
  "vectors": [
    {
      "name": "<unique, stable>",
      "group": "positive | header | key | frame | incomplete | trailer | anchor | encoding",
      "description": "<what it exercises>",
      "reader_keys": ["<key name>", "..."],
      "object_b64": "<base64 of the object, for objects of 64 KiB or less>",
      "object_file": "<path relative to vectors/, for larger objects>",
      "object_sha256_hex": "<64 hex, always present>",
      "cp_record": null,
      "inputs": null,
      "intermediates": null,
      "expected": {
        "structure": "complete | truncated | incomplete | invalid",
        "incomplete_reason": "missing_final | partial_frame",
        "error": "<Section 11 code>",
        "error_frame_index": 0,
        "authenticity": "anchored | unanchored | mismatch",
        "mismatch_field": "byte_len | content_digest | status | hash_chain_head",
        "data_frames": 0,
        "pt_len": 0,
        "chain_count": 0,
        "chain_head_hex": "<64 hex>",
        "payload_sha256_hex": "<64 hex of P, or of the authenticated prefix for incomplete>"
      }
    }
  ]
}
```

- Exactly one of `object_b64` and `object_file` is present.
- `cp_record` is null or `{"status", "byte_len", "content_digest",
  "hash_chain_head"}`, in the Control Plane's string formats.
- `expected` members that do not apply to an outcome are omitted. For example,
  `error` appears only with `invalid`, and `incomplete_reason` only with
  `incomplete`.
- **`inputs`** is present for every vector whose object the writer produced
  unmodified:

  ```
  {"recipient", "frame_pt_max", "budget", "eph_private_hex", "data_key_hex",
   "wrap_nonce_hex", "records_b64": [...], "capture_failure_after_record": null | k}
  ```

  `records_b64` is the sequence of records pushed. `capture_failure_after_record`
  is the 1-based count of records pushed before a capture failure is signalled.
  The remaining records are still pushed, and are discarded (Section 9.3).

  So that the object is reproducible, a vector writer packs greedily: every DATA
  frame except the last carries exactly `frame_pt_max` bytes. When the budget
  stops it, it seals no shorter prefix (it does not use the W3 MAY). That is the
  writer of Section 9.4 exactly.
- **`intermediates`** is present for positive vectors, to help debug a key
  schedule:

  ```
  {"kid_hex", "ecdh_x_hex", "kek_info_hex", "kek_hex", "wrap_aad_hex",
   "data_key_hex", "first_data_nonce_hex", "final_nonce_hex", "final_aad_hex"}
  ```

### 16.3 Obligations

- **Readers.** Every reader MUST run every vector:
  - load the keys named in `reader_keys` into its keyring;
  - read the object with `cp_record` if it is non-null;
  - produce the `expected` structure, authenticity, error code and
    `error_frame_index`;
  - for non-invalid outcomes, produce `data_frames`, `pt_len`, `chain_count`,
    `chain_head_hex` and `payload_sha256_hex`.
- **Writer.** The writer MUST reproduce every vector that has `inputs`, byte for
  byte, from those inputs.
- **Key canonicalisation.** Every component that computes `kid` (the Gateway, the
  Control Plane and readers) MUST map every `keys` entry's `public_spki_der_hex` to
  its `kid_hex`.
- **Generator self-check.** The generator MUST run its own reader over every vector
  and fail if any outcome differs from `expected`. A new vector MUST be accepted by
  at least one reader other than the Gateway's before it is committed.
- **Immutability.** Published vectors are never edited. A corrected or additional
  case gets a new name.

### 16.4 Keys

| Key | Use |
|---|---|
| `A` | The default recipient |
| `B` | A second recipient, for `kid` and key mix-up cases |
| `A-compressed` | Public only: key A's point in a compressed-form SPKI (59 bytes); its `kid_hex` equals A's |
| `A-explicit-tag` | Public only: key A in a DER that a lenient parser accepts but that is not canonical (for example a long-form length), if the generator's encoder can produce one; its `kid_hex` equals A's |

These are test keys generated for the vectors and used nowhere else.

### 16.5 Cases

Unless stated otherwise, a vector derives from `complete-basic`: recipient `A`,
`frame_pt_max = 16`, a budget large enough that nothing is truncated, and
`reader_keys = ["A"]`. "Re-sealed" means the generator re-encrypts the named frame
with the vector's data key, the way a key holder could. The cases are listed
by group.

**Positive.** Every case here is produced by the writer from `inputs`, and has
`intermediates`.

| Name | Construction and properties exercised | Expected |
|---|---|---|
| `complete-basic` | Header plus `o`, `i`, `r` and `m` events. Markers: one `file-transfer`, one `port_forward.opened`/`.closed` pair and one `x11_forward.opened`/`.closed` pair. At least 3 DATA frames. One record and one multi-byte UTF-8 character each span a frame boundary. With `cp_record`. | complete, anchored |
| `complete-unanchored` | `complete-basic` without `cp_record` | complete, unanchored |
| `complete-exact-multiple` | `\|P\|` is an exact multiple of `frame_pt_max`, so the last DATA frame is full | complete, anchored |
| `complete-fpm-1` | `frame_pt_max = 1`: one byte per DATA frame | complete, anchored |
| `complete-fpm-max` | `frame_pt_max = 1 048 576`; one DATA frame of exactly 2^20 bytes (`object_file`) | complete, anchored |
| `complete-many-frames` | `frame_pt_max = 1`; at least 65 537 DATA frames, so the index uses more than its low 16 bits (`object_file`) | complete, anchored |
| `truncated-at-record-boundary` | The budget stops sealing where `P` ends in LF | truncated, anchored; partial record absent |
| `truncated-mid-record` | The budget stops sealing inside a record. `chain_count` excludes the partial record; `pt_len` includes it. | truncated, anchored |
| `truncated-zero-frames` | `budget = 243`: header and FINAL only. `pt_len = 0`, `chain_count = 0`, `chain_head = 0^32`. | truncated, anchored |
| `truncated-capture-failure` | `capture_failure_after_record = 5` with an ample budget | truncated, anchored |
| `ecdh-x-leading-zero` | Ephemeral key chosen so that `Z[0] = 0x00` | complete, anchored |
| `eph-x-leading-zero` | Ephemeral key chosen so that `X(E)[0] = 0x00`; `eph_pub` is still 65 bytes | complete, anchored |

**Header.** Each case is a mutation of `complete-basic`, or the named bytes.

| Name | Construction | Expected |
|---|---|---|
| `empty-object` | Zero bytes | invalid `unsupported_format` |
| `magic-slrec1` | A pre-1.0 SLREC1 object | invalid `unsupported_format` |
| `magic-other` | First six bytes `SLREC3` | invalid `unsupported_format` |
| `alg-00`, `alg-02`, `alg-ff` | Byte 6 set to that value | invalid `unsupported_alg` |
| `flags-01`, `flags-80` | Byte 7 set to that value. The check precedes the unwrap. | invalid `unsupported_flags` |
| `fpm-0`, `fpm-over` | `frame_pt_max` set to 0, or to 1 048 577 | invalid `malformed_header` |
| `header-short` | First 172 bytes only | invalid `malformed_header` |
| `eph-len-64` | `eph_len` set to 64 | invalid `malformed_header` |
| `eph-compressed-prefix` | `eph_pub[0]` set to `0x02` | invalid `malformed_header` |
| `eph-off-curve` | One bit of `X(E)` flipped | invalid `malformed_header` |
| `eph-zero-point` | `eph_pub` = `04 \|\| 0^64` | invalid `malformed_header` |
| `wrap-len-47` | `wrap_len` set to 47 | invalid `malformed_header` |

**Key.**

| Name | Construction | Expected |
|---|---|---|
| `kid-unknown` | `complete-basic` with `reader_keys = ["B"]`. The reader MUST NOT perform an ECDH. | invalid `unknown_key` |
| `kid-relabelled` | `kid` replaced with B's; `reader_keys = ["B"]` | invalid `header_auth_failed` |
| `fpm-in-range-edited` | `frame_pt_max` changed from 16 to 17 | invalid `header_auth_failed` |
| `wrap-nonce-flipped` | One bit of `wrap_nonce` flipped | invalid `header_auth_failed` |
| `wrapped-key-flipped` | One bit of `wrapped_key` flipped | invalid `header_auth_failed` |
| `eph-substituted` | `eph_pub` replaced by a different valid point | invalid `header_auth_failed` |

**Frame.**

| Name | Construction | Expected |
|---|---|---|
| `data-ct-flipped` | One ciphertext bit of frame 1 flipped | invalid `frame_auth_failed`, index 1 |
| `data-tag-flipped` | One tag bit of frame 0 flipped | invalid `frame_auth_failed`, index 0 |
| `frames-swapped` | Frames 0 and 1 exchanged | invalid `frame_auth_failed`, index 0 |
| `frame-duplicated` | Frame 1 repeated after itself | invalid `frame_auth_failed`, index 2 |
| `frame-deleted` | Frame 1 removed | invalid `frame_auth_failed`, index 1 |
| `index-skipped` | FINAL re-sealed at index `n + 1`, as the SLREC1 writer's lost-index defect would | invalid `frame_auth_failed`, index `n` |
| `frame-from-other-object` | Frame 1 replaced by frame 1 of another object sealed to A | invalid `frame_auth_failed`, index 1 |
| `type-data-to-final-same-size` | `frame_pt_max = 64` and a 49-byte DATA frame 0, whose type is set to `0x01` | invalid `frame_auth_failed`, index 0 |
| `type-final-to-data-same-size` | Same object; the FINAL type set to `0x00` | invalid `frame_auth_failed`, index `n` |
| `type-data-to-final-size` | The type of frame 0 set to `0x01` (`ct_len` 32, not 65) | invalid `malformed_frame`, index 0 |
| `type-unknown` | The type of frame 0 set to `0x02` | invalid `malformed_frame`, index 0 |
| `data-empty` | A DATA frame 0 re-sealed with an empty plaintext (`ct_len = 16`) | invalid `malformed_frame`, index 0 |
| `data-ct-len-over` | `ct_len` of frame 0 set to `frame_pt_max + 17` | invalid `malformed_frame`, index 0 |
| `data-ct-len-huge` | `ct_len` of frame 0 set to `0xFFFFFFFF`. Bounds are checked before the bytes remaining. | invalid `malformed_frame`, index 0 |
| `final-ct-len-64` | The FINAL `ct_len` set to 64 | invalid `malformed_frame`, index `n` |
| `trailing-byte` | One `0x00` byte appended | invalid `trailing_data` |
| `two-finals` | The FINAL frame appended again | invalid `trailing_data` |

**Incomplete.**

| Name | Construction | Expected |
|---|---|---|
| `missing-final` | FINAL frame removed | incomplete `missing_final`, unanchored |
| `missing-final-with-record` | `missing-final` with the `cp_record` of `complete-basic` | incomplete `missing_final`, mismatch `byte_len` |
| `cut-in-final` | Object cut 3 bytes into the FINAL frame | incomplete `partial_frame` |
| `cut-in-data` | Object cut 7 bytes into frame 1 | incomplete `partial_frame`; prefix = frame 0's plaintext |
| `header-only` | First 173 bytes only | incomplete `missing_final`, `data_frames = 0` |

**Trailer.** In each case the FINAL frame is re-sealed by the generator.

| Name | Construction | Expected |
|---|---|---|
| `trailer-status-02` | `status = 0x02` | invalid `malformed_trailer` |
| `trailer-pt-len` | `pt_len` one more than `\|P\|` | invalid `trailer_mismatch` |
| `trailer-complete-partial-record` | A payload that ends without LF, sealed with `status = COMPLETE` | invalid `trailer_mismatch` |
| `trailer-chain-count` | `chain_count` one more than the true value | invalid `chain_mismatch` |
| `trailer-chain-head` | `chain_head = 0^32` | invalid `chain_mismatch` |

**Anchor.**

| Name | Construction | Expected |
|---|---|---|
| `forged-same-length` | A new object built from A's **public** key only, with a different payload of exactly the same `\|object\|` as `complete-basic`, given `complete-basic`'s `cp_record` | complete, mismatch `content_digest` |
| `forged-unanchored` | The same object with no `cp_record` | complete, unanchored. A valid structure does not prove authenticity. |
| `record-byte-len` | `complete-basic` with `cp_record.byte_len` one less | complete, mismatch `byte_len` |
| `record-status` | `complete-basic` with `cp_record.status = "truncated"` | complete, mismatch `status` |
| `record-status-failed` | `complete-basic` with `cp_record.status = "failed"` and its true digest | complete, anchored |
| `record-chain-head` | `complete-basic` with `cp_record.hash_chain_head` changed | complete, mismatch `hash_chain_head` |

`limit_exceeded` has no vector, because an object over 2^38 bytes cannot be shipped.
Each reader tests it on its own, with a length it fakes.

**Encoding.** These run against the key-canonicalisation obligation, not the reader.

| Name | Construction | Expected |
|---|---|---|
| `kid-compressed-spki` | `A-compressed` SPKI | `kid` = `A.kid_hex` |
| `kid-noncanonical-der` | `A-explicit-tag` SPKI, if generated | `kid` = `A.kid_hex` |
| `writer-from-compressed` | The writer given `A-compressed`; otherwise the `complete-basic` inputs | object identical to `complete-basic` |

---

## 17. References

### 17.1 Normative

- **[RFC2119]** Bradner, S., "Key words for use in RFCs to Indicate Requirement
  Levels", BCP 14, RFC 2119.
- **[RFC8174]** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key
  Words", BCP 14, RFC 8174.
- **[RFC5116]** McGrew, D., "An Interface and Algorithms for Authenticated
  Encryption", RFC 5116.
- **[RFC5869]** Krawczyk, H. and P. Eronen, "HMAC-based Extract-and-Expand Key
  Derivation Function (HKDF)", RFC 5869.
- **[RFC5480]** Turner, S., et al., "Elliptic Curve Cryptography Subject Public Key
  Information", RFC 5480.
- **[RFC8259]** Bray, T., Ed., "The JavaScript Object Notation (JSON) Data
  Interchange Format", RFC 8259.
- **[RFC3629]** Yergeau, F., "UTF-8, a transformation format of ISO 10646",
  RFC 3629.
- **[ASCIICAST2]** asciinema, "asciicast v2",
  <https://docs.asciinema.org/manual/asciicast/v2/>.
- **FIPS 180-4**, "Secure Hash Standard (SHS)".

### 17.2 Informative

- **[RFC9180]** Barnes, R., et al., "Hybrid Public Key Encryption", RFC 9180. Cited
  for the DHKEM construction (Section 4.1), public-key validation (Section 7.1.4) and
  key commitment (Section 9.5).
- **[HRRV15]** Hoang, V.T., Reyhanitabar, R., Rogaway, P. and D. Vizár, "Online
  Authenticated-Encryption and its Nonce-Reuse Misuse-Resistance", CRYPTO 2015,
  IACR ePrint 2015/189. The STREAM construction.
- **[AEAD-LIMITS]** Günther, F., Thomson, M. and C. A. Wood, "Usage Limits on AEAD
  Algorithms", draft-irtf-cfrg-aead-limits-13 (work in progress).
- **[LGR20]** Len, J., Grubbs, P. and T. Ristenpart, "Partitioning Oracle
  Attacks". The reference RFC 9180 Section 9.5 cites.

---

## Appendix A. Differences from SLREC1 (informative)

SLREC1 is the pre-1.0 format. 1.0 readers reject it (Section 14). Its header is
`"SLREC1" | alg u8 | reserved u8 | ephLen u16 | ephPub | wrapNonce(12) | wrapLen
u16 | wrappedKey`, followed by frames of the form `ctLen u32 | ct`.

| Area | SLREC1 | SLREC2 |
|---|---|---|
| Unknown `alg` / reserved byte | Not checked by every reader | Rejected as `unsupported_*` |
| Recipient key identifier | None; readers must guess the key after a rotation | `kid` in the header, bound into the KEK info and the wrap AAD |
| KEK info | Binds the ephemeral key only | Binds the ephemeral key and `kid` |
| Wrap AAD | A constant label | Label and `header[0..125)` |
| End of stream | None: a tail-truncated object decrypts cleanly | Authenticated FINAL frame with status, length and chain head |
| Frame header | `ctLen` only, unbounded | `type` + `ct_len`, bounded per type |
| Nonce / AAD | `0^4 \|\| u64(i)` / `u64(i)` | `0^3 \|\| u64(i) \|\| u8(type)` / `u64(i) \|\| u8(type)` |
| Ephemeral key encoding | Any length accepted by some readers | Exactly 65 bytes, uncompressed |
| Write failure | The index advances before the append, so a later frame lands at the wrong position and the whole object becomes unreadable | Reserve-then-seal, advance-after-append, and a TRUNCATED final frame: the object stays readable and verifiable |
| Hash chain | Extended before sealing, so it can cover lines that were never written | Covers sealed records only |
| Authenticity anchor | Not checked by readers | Readers MUST check `content_digest` when a record is available |
