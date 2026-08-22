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