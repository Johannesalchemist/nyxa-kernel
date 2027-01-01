"""Statistik fuer Vergleichs-Gates (Vorschlag nano02-gates-v3-proposed). Reine Standardbibliothek.
wilson(): Wilson-Intervall einer Anteils. paired_ni_lower(): Newcombe-Intervall (Methode 10) fuer die Differenz zweier
GEPAARTER Anteile (Modell vs. Baseline auf denselben Items); einseitig z=1.645. Nicht-Unterlegenheit: lower >= -delta."""
import math
Z1 = 1.6448536269514722   # einseitig 95 %
Z2 = 1.959963984540054    # zweiseitig 95 %
def wilson(k, n, z=Z2):
    if n == 0: return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)
def paired_counts(model_ok, base_ok):
    n11 = sum(1 for m, b in zip(model_ok, base_ok) if m and b); n10 = sum(1 for m, b in zip(model_ok, base_ok) if m and not b)
    n01 = sum(1 for m, b in zip(model_ok, base_ok) if not m and b); n00 = len(model_ok) - n11 - n10 - n01
    return n11, n10, n01, n00
def paired_ni_lower(n11, n10, n01, n00, z=Z1):
    """Untere Schranke der Differenz p_model - p_base (gepaart). Fail closed bei n == 0."""
    n = n11 + n10 + n01 + n00
    if n == 0: return -1.0
    p1, p2 = (n11 + n10) / n, (n11 + n01) / n
    l1, _ = wilson(n11 + n10, n, z); _, u2 = wilson(n11 + n01, n, z)
    A = (n11 + n10) * (n11 + n01) * (n00 + n01) * (n00 + n10); B = n11 * n00 - n10 * n01
    C = B - n / 2 if B > n / 2 else (0.0 if B >= 0 else B)
    phi = C / math.sqrt(A) if A > 0 else 0.0
    a, b = p1 - l1, u2 - p2
    return (p1 - p2) - math.sqrt(max(0.0, a * a + b * b - 2 * phi * a * b))
