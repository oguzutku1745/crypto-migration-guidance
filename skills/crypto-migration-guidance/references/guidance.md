# Choosing destinations

Starting points, not answers. Open the current edition of each source during the review, check for amendments, and cite the section that supports the claim.

## Usual directions

| Current | Direction | Check first |
|---|---|---|
| RSA, ECDSA, EdDSA signatures (P-256, P-384, secp256k1, Ed25519) | ML-DSA. SLH-DSA or LMS/XMSS for firmware and long-lived roots where size or state is acceptable | Every signer *and* verifier, the identifier registered for the format, key and signature size limits |
| RSA key transport, DH, ECDH, ECIES | ML-KEM, commonly hybrid with X25519 or P-256 in TLS | Lifetime of the captured data, peer support, who terminates the connection |
| SHA-1 or MD5 in signatures or MACs | SHA-256 or stronger, HMAC-SHA-256 | Which senders still use it, retries in flight |
| 3DES, RC4, Blowfish | AES-GCM or ChaCha20-Poly1305 | Old ciphertext still needs a reader |
| bcrypt, PBKDF2, scrypt, plain hashes for passwords | Argon2id | Memory under concurrent logins, input truncation, reader before writer, rehash on login |
| AES-GCM with random nonces | Same cipher, new key before the documented invocation limit | All writers sharing the key, including restarts |
| AES-256, HMAC-SHA-256, SHA-256 | Stays. No row unless a binding rule applies | Do not raise to SHA-384 because signatures are changing |

**Choosing a parameter set.** If the format, provider or library allows only one, use it. Otherwise start from ML-DSA-65 and ML-KEM-768. Go down a level only when a limit you can cite rules the default out: a field size, device, supported verifier or measured cost. Go up a level for a root of trust or a long-lived key when the larger size fits, or when a profile that binds the system requires it. Name the deciding limit in the Recommendation, and use the same level for the same limits across rows. Experts differ here: [NCSC](https://www.ncsc.gov.uk/paper/next-steps-in-preparing-for-post-quantum-cryptography) names these defaults as a balance of security and efficiency, while [CIRG](https://cirg.org/statements/1/) advises the highest level each application can support. Check both for changes. Record the choice as a candidate until the verifier has accepted it.

Moving between elliptic curves, or from RSA to ECDSA, does not address the quantum reason.

## Sources

- Transition: [NIST PQC project](https://csrc.nist.gov/projects/post-quantum-cryptography), [NIST IR 8547](https://csrc.nist.gov/pubs/ir/8547/final), [NIST CSWP 39 on crypto agility](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-crypto-agility/final), [UK NCSC](https://www.ncsc.gov.uk/paper/next-steps-in-preparing-for-post-quantum-cryptography).
- Algorithms and sizes: [FIPS 203 ML-KEM](https://csrc.nist.gov/pubs/fips/203/final), [FIPS 204 ML-DSA](https://csrc.nist.gov/pubs/fips/204/final), [FIPS 205 SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final).
- Tokens and credentials: [ML-DSA for JOSE and COSE](https://www.rfc-editor.org/rfc/rfc9964.html), [JWT best practice](https://www.rfc-editor.org/rfc/rfc8725.html), [WebAuthn](https://www.w3.org/TR/webauthn-3/).
- Passwords: [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [RFC 9106](https://www.rfc-editor.org/rfc/rfc9106.html).
- AES-GCM limits: [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final). The limit is in the PDF, not on that page; the [2025 call for comments](https://csrc.nist.gov/pubs/sp/800/38/d/r1/iprd) restates it on the page. Check for a newer call.
- Blockchains: the network's own roadmap and the account or signature standard in use.
- [NSA CNSA 2.0](https://www.nsa.gov/Cybersecurity/Post-Quantum-Cybersecurity-Resources/) binds national security systems. Cite it for others as one profile, not as a requirement.

For the provider or library in the row, use its own documentation, release notes and the published source of the locked version. A library that can represent an algorithm may sit under an SDK that refuses it: check the layer that decides.

## Weighing them

Say when professionals broadly agree, when advice depends on the setting, and when it is disputed. An omission from one profile is not evidence that an algorithm is broken. State the assumption behind size and speed figures and link where they come from; when nothing comparable exists, propose the measurement.

**Hybrid or standalone** is the team's decision. Hybrid keeps protection if either component fails, and costs size, complexity and a second retirement. Standalone is smaller and simpler, and relies on the newer algorithm alone. Accepting *either* of two signatures during a transition is not hybrid protection: security is that of the weaker one until the old path is removed.
