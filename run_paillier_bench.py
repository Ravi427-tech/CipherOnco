"""Reproducible benchmark for Paillier Homomorphic Encryption in Federated Learning.

Measures key generation, fixed-point encoding + encryption, homomorphic
ciphertext aggregation across K=5 simulated hospitals, decryption, and
ciphertext payload expansion across key sizes (128 to 2048 bits).
"""

import json
import math
import random
import secrets
import time
from pathlib import Path


def is_probable_prime(n: int, k: int = 24) -> bool:
    """Miller-Rabin primality test."""
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small_primes:
        if n == p:
            return True
        if n % p == 0:
            return False
    r, d = 0, n - 1
    while d % 2 == 0:
        r += 1
        d //= 2
    for _ in range(k):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def gen_prime(bits: int) -> int:
    """Generate a random prime of exact bit length."""
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if is_probable_prime(candidate):
            return candidate


def paillier_keygen(key_bits: int):
    """Generate Paillier public (n, g) and private (lam, mu) keys."""
    half = key_bits // 2
    while True:
        p = gen_prime(half)
        q = gen_prime(key_bits - half)
        if p == q:
            continue
        n = p * q
        if math.gcd(n, (p - 1) * (q - 1)) == 1:
            break
    lam = math.lcm(p - 1, q - 1)
    g = n + 1
    n_sq = n * n
    # With g = n + 1, L((1+n)^lam mod n^2) = lam mod n
    mu = pow(lam, -1, n)
    return (n, g, n_sq), (lam, mu)


def paillier_encrypt(pub, m_int: int) -> int:
    """Encrypt non-negative integer m_int < n using Paillier."""
    n, g, n_sq = pub
    m = m_int % n
    while True:
        r = secrets.randbelow(n - 1) + 1
        if math.gcd(r, n) == 1:
            break
    # Fast g = n + 1 optimization: g^m mod n^2 = (1 + m*n) mod n^2
    gm = (1 + m * n) % n_sq
    rn = pow(r, n, n_sq)
    return (gm * rn) % n_sq


def paillier_decrypt(pub, priv, c: int) -> int:
    """Decrypt ciphertext c."""
    n, _, n_sq = pub
    lam, mu = priv
    u = pow(c, lam, n_sq)
    l_val = (u - 1) // n
    return (l_val * mu) % n


def benchmark():
    key_sizes = [128, 256, 512, 1024, 2048]
    dim = 12  # Matches CipherOnco 12-D radiomic/biomarker weight vector
    num_clients = 5  # Matches 5-institution setup
    scale = 10**6  # Fixed-point precision for signed weight deltas

    rng = random.Random(42)
    # Use the 8 observed deltas from Fig 8.4 + 4 remaining vector dimensions
    sample_deltas = [
        0.0084, 0.0075, 0.0072, 0.0072,
        0.0090, 0.0128, -0.0005, 0.0069,
        0.0041, -0.0032, 0.0055, 0.0028,
    ]
    client_vectors = [
        [d + rng.uniform(-0.001, 0.001) for d in sample_deltas]
        for _ in range(num_clients)
    ]

    results = []
    for bits in key_sizes:
        t0 = time.perf_counter()
        pub, priv = paillier_keygen(bits)
        keygen_ms = (time.perf_counter() - t0) * 1000.0
        n, _, n_sq = pub

        # Encode signed deltas into [0, n) using offset/two's-complement modular wrap
        encoded_clients = [
            [(int(round(v * scale))) % n for v in vec]
            for vec in client_vectors
        ]

        # Measure per-client encryption of 12-D vector
        t_enc_start = time.perf_counter()
        encrypted_clients = [
            [paillier_encrypt(pub, m) for m in vec]
            for vec in encoded_clients
        ]
        enc_total_ms = (time.perf_counter() - t_enc_start) * 1000.0
        enc_per_client_ms = enc_total_ms / num_clients

        # Measure server homomorphic aggregation (ciphertext multiplication mod n^2)
        t_agg_start = time.perf_counter()
        agg_cipher = []
        for j in range(dim):
            prod = 1
            for k in range(num_clients):
                prod = (prod * encrypted_clients[k][j]) % n_sq
            agg_cipher.append(prod)
        agg_ms = (time.perf_counter() - t_agg_start) * 1000.0

        # Measure decryption + unscaling
        t_dec_start = time.perf_counter()
        dec_vals = []
        for c in agg_cipher:
            raw = paillier_decrypt(pub, priv, c)
            if raw > n // 2:
                raw -= n
            dec_vals.append(raw / (scale * num_clients))
        dec_ms = (time.perf_counter() - t_dec_start) * 1000.0

        # Verify exactness against plaintext FedAvg
        plaintext_avg = [
            sum(client_vectors[k][j] for k in range(num_clients)) / num_clients
            for j in range(dim)
        ]
        max_abs_err = max(abs(a - b) for a, b in zip(dec_vals, plaintext_avg))

        # Payload sizes (bytes): plaintext 12 * 4B float32 = 48B; ciphertext 12 * (2*bits/8) bytes
        plaintext_bytes = dim * 4
        ciphertext_bytes = dim * ((2 * bits) // 8)
        expansion = ciphertext_bytes / plaintext_bytes

        row = {
            "key_bits": bits,
            "keygen_ms": round(keygen_ms, 3),
            "enc_per_client_12d_ms": round(enc_per_client_ms, 3),
            "agg_5clients_12d_ms": round(agg_ms, 4),
            "dec_12d_ms": round(dec_ms, 3),
            "plaintext_bytes_12d": plaintext_bytes,
            "ciphertext_bytes_12d": ciphertext_bytes,
            "expansion_factor": round(expansion, 1),
            "max_abs_err": float(f"{max_abs_err:.2e}"),
            "est_enc_1k_ms": round(enc_per_client_ms * (1000.0 / dim), 1),
        }
        results.append(row)
        print(row)

    out_path = Path(__file__).with_name("paillier_bench.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Saved:", out_path)


if __name__ == "__main__":
    benchmark()
