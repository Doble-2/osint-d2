"""Offline regression benchmark. Labels describe fictional owners, independent of the verdict."""

from core.domain.models import SocialProfile
from core.services.trust_anchor import TrustAnchor, build_reference_from_profiles, verify_profile


def test_synthetic_attribution():
    name = "Alex Vega"
    email = "alex@example.invalid"
    anchor = SocialProfile(
        network_name="atlas", username="orbit", url="https://atlas.invalid/orbit",
        exists=True, metadata={"name": name, "location": "Lima", "email": email},
    )
    reference = build_reference_from_profiles([anchor], [TrustAnchor.parse("atlas:orbit")])
    # The anchor itself is excluded. All candidates have the same handle.
    cases = [
        ("same mailbox", True, {"email": email}),
        ("same name and city", True, {"name": name, "location": "Lima"}),
        ("moved city", True, {"name": name, "location": "Quito"}),
        ("private profile", True, {}),
        ("unrelated handle", False, {}),
        ("different name", False, {"name": "Sam Luna", "location": "Lima"}),
        ("namesake", False, {"name": name}),
        ("local namesake", False, {"name": name, "location": "Lima"}),
    ]
    counts = {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
    for i, (label, owner, metadata) in enumerate(cases):
        candidate = SocialProfile(
            network_name=f"sample{i}", username="orbit", url=f"https://sample{i}.invalid/orbit",
            exists=True, metadata=metadata,
        )
        accepted = verify_profile(candidate, reference).verified
        outcome = ("T" if accepted == owner else "F") + ("P" if accepted else "N")
        counts[outcome] += 1
        print(outcome, label)
    print(counts)
    tp, fp, tn, fn = (counts[key] for key in ("TP", "FP", "TN", "FN"))
    assert tp + fp and tp + fn and fp + tn
    print(f"Precision {tp/(tp+fp):.1%}, recall {tp/(tp+fn):.1%}, false positive rate {fp/(fp+tn):.1%}")
    assert tp >= 2 and fp <= 1, "Review the changed verdicts against the synthetic baseline"
