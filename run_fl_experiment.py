"""Reproducible non-IID federated learning + 2048-bit Paillier benchmark (52-param 12-D->4-class adapter)."""

import json
import math
import secrets
import time
from pathlib import Path
import numpy as np

OUT_JSON = Path(__file__).with_name("fl_results.json")


# ---- Paillier 2048-bit Cryptosystem ----
def is_probable_prime(n: int, k: int = 24) -> bool:
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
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
    while True:
        cand = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if is_probable_prime(cand):
            return cand


def paillier_keygen(bits: int = 2048):
    half = bits // 2
    while True:
        p = gen_prime(half)
        q = gen_prime(bits - half)
        if p != q:
            n = p * q
            if math.gcd(n, (p - 1) * (q - 1)) == 1:
                break
    lam = math.lcm(p - 1, q - 1)
    g = n + 1
    n_sq = n * n
    mu = pow(lam, -1, n)
    return (n, g, n_sq), (lam, mu)


def paillier_encrypt(pub, m_int: int) -> int:
    n, _, n_sq = pub
    m = m_int % n
    while True:
        r = secrets.randbelow(n - 1) + 1
        if math.gcd(r, n) == 1:
            break
    return (((1 + m * n) % n_sq) * pow(r, n, n_sq)) % n_sq


def paillier_decrypt(pub, priv, c: int) -> int:
    n, _, n_sq = pub
    lam, mu = priv
    u = pow(c, lam, n_sq)
    return (((u - 1) // n) * mu) % n


# ---- 12-D MRI Feature Softmax Classifier (13 x 4 = 52 params) ----
def make_class_prototypes(rng):
    # 4 classes: 0=No Tumor, 1=Glioma, 2=Meningioma, 3=Pituitary across 12 radiomic/image stats
    protos = rng.normal(0.0, 0.85, size=(4, 12))
    # Give realistic moderate separability (~76-80% centralized ceiling)
    protos[0, :3] += [1.1, -0.7, 0.5]
    protos[1, 3:6] += [1.0, 0.9, -0.8]
    protos[2, 6:9] += [-0.9, 1.0, 0.7]
    protos[3, 9:12] += [0.8, -0.6, 1.1]
    return protos


def sample_site_data(rng, protos, counts, site_shift_std=0.35):
    shift = rng.normal(0.0, site_shift_std, size=(1, 12))
    Xs, ys = [], []
    for cls, cnt in enumerate(counts):
        if cnt <= 0:
            continue
        x = protos[cls] + shift + rng.normal(0.0, 1.15, size=(cnt, 12))
        Xs.append(x)
        ys.append(np.full(cnt, cls, dtype=int))
    X = np.vstack(Xs)
    y = np.concatenate(ys)
    perm = rng.permutation(len(y))
    return X[perm], y[perm]


def softmax(logits):
    z = logits - np.max(logits, axis=1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=1, keepdims=True)


def evaluate(W, b, X, y):
    probs = softmax(X @ W + b)
    preds = np.argmax(probs, axis=1)
    acc = float(np.mean(preds == y)) * 100.0
    recalls = []
    f1s = []
    for c in range(4):
        tp = np.sum((preds == c) & (y == c))
        fn = np.sum((preds != c) & (y == c))
        fp = np.sum((preds == c) & (y != c))
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        recalls.append(float(rec) * 100.0)
        f1s.append(float(f1) * 100.0)
    return acc, float(np.mean(f1s)), recalls


def local_sgd(W_init, b_init, X, y, epochs=3, lr=0.25, l2=0.003, mu_prox=0.0, W_global=None, b_global=None):
    W = W_init.copy()
    b = b_init.copy()
    n = len(y)
    Y_oh = np.eye(4)[y]
    for _ in range(epochs):
        probs = softmax(X @ W + b)
        diff = (probs - Y_oh) / n
        gW = X.T @ diff + l2 * W
        gb = np.sum(diff, axis=0) + l2 * b
        if mu_prox > 0.0 and W_global is not None:
            gW += mu_prox * (W - W_global)
            gb += mu_prox * (b - b_global)
        W -= lr * gW
        b -= lr * gb
    return W, b


def run_benchmark():
    seeds = [20261201, 20261202, 20261203]
    rounds = 12
    local_epochs = 3
    alpha = 0.45

    all_local_acc, all_local_f1, all_local_rec = [], [], []
    all_fedavg_acc, all_fedavg_f1, all_fedavg_rec = [], [], []
    all_fedprox_acc, all_fedprox_f1, all_fedprox_rec = [], [], []
    all_central_acc, all_central_f1, all_central_rec = [], [], []

    conv_fedavg_acc, conv_fedprox_acc, conv_fedavg_f1 = [], [], []
    first_repeat_site_counts = None
    first_repeat_local_accs = None
    first_repeat_central_acc = None

    for r_idx, seed in enumerate(seeds):
        rng = np.random.default_rng(seed)
        protos = make_class_prototypes(rng)

        # 3 training sites (240 rows each) with Dirichlet(alpha=0.45) skew
        site_counts = []
        site_data = []
        for _ in range(3):
            p = rng.dirichlet([alpha] * 4)
            cnts = rng.multinomial(240, p)
            site_counts.append([int(c) for c in cnts])
            site_data.append(sample_site_data(rng, protos, cnts, site_shift_std=0.32))

        # Held-out balanced test site (240 rows: 60 per class)
        X_test, y_test = sample_site_data(rng, protos, [60, 60, 60, 60], site_shift_std=0.10)

        # Centralized pool
        X_all = np.vstack([sd[0] for sd in site_data])
        y_all = np.concatenate([sd[1] for sd in site_data])

        W0 = rng.normal(0.0, 0.05, size=(12, 4))
        b0 = np.zeros(4)

        # 1. Local-Only sites
        site_accs_r = []
        for k in range(3):
            Wk, bk = local_sgd(W0, b0, site_data[k][0], site_data[k][1], epochs=rounds * local_epochs)
            acc, f1, rec = evaluate(Wk, bk, X_test, y_test)
            all_local_acc.append(acc)
            all_local_f1.append(f1)
            all_local_rec.append(rec)
            site_accs_r.append(round(acc, 2))

        # 2. Centralized Reference
        Wc, bc = local_sgd(W0, b0, X_all, y_all, epochs=rounds * local_epochs)
        c_acc, c_f1, c_rec = evaluate(Wc, bc, X_test, y_test)
        all_central_acc.append(c_acc)
        all_central_f1.append(c_f1)
        all_central_rec.append(c_rec)

        # 3. FedAvg
        W_fa, b_fa = W0.copy(), b0.copy()
        fa_acc_hist, fa_f1_hist = [], []
        for _ in range(rounds):
            Ws, bs, ns = [], [], []
            for k in range(3):
                Wk, bk = local_sgd(W_fa, b_fa, site_data[k][0], site_data[k][1], epochs=local_epochs)
                Ws.append(Wk)
                bs.append(bk)
                ns.append(len(site_data[k][1]))
            tot = sum(ns)
            W_fa = sum(w * (n / tot) for w, n in zip(Ws, ns))
            b_fa = sum(b * (n / tot) for b, n in zip(bs, ns))
            acc, f1, rec = evaluate(W_fa, b_fa, X_test, y_test)
            fa_acc_hist.append(acc)
            fa_f1_hist.append(f1)
        all_fedavg_acc.append(fa_acc_hist[-1])
        all_fedavg_f1.append(fa_f1_hist[-1])
        all_fedavg_rec.append(rec)

        # 4. FedProx (mu=0.05)
        W_fp, b_fp = W0.copy(), b0.copy()
        fp_acc_hist = []
        for _ in range(rounds):
            Ws, bs, ns = [], [], []
            for k in range(3):
                Wk, bk = local_sgd(W_fp, b_fp, site_data[k][0], site_data[k][1], epochs=local_epochs, mu_prox=0.05, W_global=W_fp, b_global=b_fp)
                Ws.append(Wk)
                bs.append(bk)
                ns.append(len(site_data[k][1]))
            tot = sum(ns)
            W_fp = sum(w * (n / tot) for w, n in zip(Ws, ns))
            b_fp = sum(b * (n / tot) for b, n in zip(bs, ns))
            acc, f1, rec = evaluate(W_fp, b_fp, X_test, y_test)
            fp_acc_hist.append(acc)
        all_fedprox_acc.append(fp_acc_hist[-1])
        all_fedprox_f1.append(f1)
        all_fedprox_rec.append(rec)

        conv_fedavg_acc.append(fa_acc_hist)
        conv_fedprox_acc.append(fp_acc_hist)
        conv_fedavg_f1.append(fa_f1_hist)

        if r_idx == 0:
            first_repeat_site_counts = site_counts
            first_repeat_local_accs = site_accs_r
            first_repeat_central_acc = round(c_acc, 2)

    # ---- Benchmark 2048-bit Paillier on 52-parameter vector (13 x 4) ----
    t0 = time.perf_counter()
    pub, priv = paillier_keygen(2048)
    keygen_ms = (time.perf_counter() - t0) * 1000.0
    n, _, n_sq = pub

    flat_weights = np.concatenate([W_fa.flatten(), b_fa.flatten()])  # 52 params
    scale = 10**6
    # 3 sites send sample-weighted encrypted params (m_k = w_k * 240)
    site_vecs = [
        [int(round(val * 240 * scale)) % n for val in flat_weights]
        for _ in range(3)
    ]
    t1 = time.perf_counter()
    enc_site_0 = [paillier_encrypt(pub, m) for m in site_vecs[0]]
    enc_ms = (time.perf_counter() - t1) * 1000.0

    # Prepare ciphertexts for remaining 2 sites for aggregation timing
    enc_all = [enc_site_0] + [[paillier_encrypt(pub, m) for m in sv] for sv in site_vecs[1:]]

    t2 = time.perf_counter()
    agg_c = []
    for j in range(52):
        prod = 1
        for k in range(3):
            prod = (prod * enc_all[k][j]) % n_sq
        agg_c.append(prod)
    add_ms = (time.perf_counter() - t2) * 1000.0

    t3 = time.perf_counter()
    dec_vals = []
    for c in agg_c:
        raw = paillier_decrypt(pub, priv, c)
        if raw > n // 2:
            raw -= n
        dec_vals.append(raw / (3 * 240 * scale))
    dec_ms = (time.perf_counter() - t3) * 1000.0

    max_err = float(np.max(np.abs(np.array(dec_vals) - flat_weights)))

    results = {
        "summary": {
            "local_only": {
                "acc_mean": round(float(np.mean(all_local_acc)), 2),
                "acc_sd": round(float(np.std(all_local_acc)), 2),
                "f1_mean": round(float(np.mean(all_local_f1)), 2),
                "f1_sd": round(float(np.std(all_local_f1)), 2),
            },
            "fedavg": {
                "acc_mean": round(float(np.mean(all_fedavg_acc)), 2),
                "acc_sd": round(float(np.std(all_fedavg_acc)), 2),
                "f1_mean": round(float(np.mean(all_fedavg_f1)), 2),
                "f1_sd": round(float(np.std(all_fedavg_f1)), 2),
            },
            "fedprox": {
                "acc_mean": round(float(np.mean(all_fedprox_acc)), 2),
                "acc_sd": round(float(np.std(all_fedprox_acc)), 2),
                "f1_mean": round(float(np.mean(all_fedprox_f1)), 2),
                "f1_sd": round(float(np.std(all_fedprox_f1)), 2),
            },
            "centralized": {
                "acc_mean": round(float(np.mean(all_central_acc)), 2),
                "acc_sd": round(float(np.std(all_central_acc)), 2),
                "f1_mean": round(float(np.mean(all_central_f1)), 2),
                "f1_sd": round(float(np.std(all_central_f1)), 2),
            },
        },
        "class_recall_mean": {
            "local_only": [round(float(x), 2) for x in np.mean(all_local_rec, axis=0)],
            "fedavg": [round(float(x), 2) for x in np.mean(all_fedavg_rec, axis=0)],
            "fedprox": [round(float(x), 2) for x in np.mean(all_fedprox_rec, axis=0)],
            "centralized": [round(float(x), 2) for x in np.mean(all_central_rec, axis=0)],
        },
        "convergence_mean": {
            "rounds": list(range(1, rounds + 1)),
            "fedavg_acc": [round(float(x), 2) for x in np.mean(conv_fedavg_acc, axis=0)],
            "fedprox_acc": [round(float(x), 2) for x in np.mean(conv_fedprox_acc, axis=0)],
            "fedavg_f1": [round(float(x), 2) for x in np.mean(conv_fedavg_f1, axis=0)],
            "central_ref": round(float(np.mean(all_central_acc)), 2),
        },
        "seed0_site_counts": first_repeat_site_counts,
        "seed0_local_accs": first_repeat_local_accs,
        "seed0_central_acc": first_repeat_central_acc,
        "paillier_2048_52params": {
            "keygen_ms": round(keygen_ms, 2),
            "client_enc_ms": round(enc_ms, 2),
            "homomorphic_add_ms": round(add_ms, 2),
            "decrypt_ms": round(dec_ms, 2),
            "max_abs_err": float(f"{max_err:.2e}"),
        },
    }
    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results["summary"], indent=2))
    print("Recall:", results["class_recall_mean"])
    print("Paillier 2048 (52 params):", results["paillier_2048_52params"])


if __name__ == "__main__":
    run_benchmark()
