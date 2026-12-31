from evaluation.evaluate_samples import evaluate_samples

def test_labeled_samples_are_detected_with_supported_evidence() -> None:
    metrics = evaluate_samples(write_reports=False)
    assert metrics["false_negative"] == 0
    assert metrics["evidence_rejected"] == 0
    assert metrics["recall"] == 1.0
    assert metrics["evidence_supported"] > 0
