# Baseline results — 2023-24/2024-25 test set

| Approach | Accuracy |
|---|---|
| Always predict home | 43.4% |
| Random Forest (10 features) | 51.2% |
| Bookmaker favourite (Bet365) | 56.7% |

Log loss: 1.012

The model never predicts draws — they are 23% of outcomes with no
distinctive feature signature, so "draw" is never the argmax class.

Top features: away shots on target (0.21), home shots on target (0.20).

## Calibration

| Method | Log loss | Accuracy |
|---|---|---|
| Raw forest | 1.0101 | 52.1% |
| Sigmoid (Platt) | 1.0176 | 50.9% |
| Isotonic | 1.0581 | 52.0% |

Isotonic overfit the 379-match calibration set. Sigmoid slightly increased
log loss but substantially improved reliability where it matters: raw
probabilities in the 60-70% band resolved at 55.7% actual, sigmoid at 61.4%.
Since the product surfaces probabilities directly, reliability was preferred
over marginal log loss.

## Feature iteration

| Feature set | Accuracy | Log loss |
|---|---|---|
| 10 features (form, goals, shots, rest) | 51.2% | 1.012 |
| 14 features (+ venue form, h2h, season stage) | 52.7% | 0.999 |
| Bookmaker favourite | 57.0% | — |
| Always home | 43.5% | — |

Head-to-head history ranked second in feature importance (0.128), behind only
away shots on target. Venue-specific form outranked general form for both sides.
Rest days contributed least (0.030 each) and are candidates for removal.