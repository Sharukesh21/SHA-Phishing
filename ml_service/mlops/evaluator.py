from typing import Any
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


def evaluate_predictions(
    y_true: list[int],
    y_prob: list[float],
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute precision, recall, F1, PR-AUC, Brier score, FP/FN rates, and confusion matrix."""
    y_pred = [1 if p >= threshold else 0 for p in y_prob]
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    fnr = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    return {
        'precision': round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        'recall': round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        'f1': round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        'pr_auc': round(float(average_precision_score(y_true, y_prob)), 4) if len(set(y_true)) > 1 else 0.0,
        'brier_score': round(float(brier_score_loss(y_true, y_prob)), 4),
        'false_positive_rate': round(float(fpr), 4),
        'false_negative_rate': round(float(fnr), 4),
        'confusion_matrix': {'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp)},
    }
