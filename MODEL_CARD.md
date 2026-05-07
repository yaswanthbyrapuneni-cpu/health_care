# AarogyaAI Model Card

## Intended Use

AarogyaAI is a screening and triage assistant for community health workers in rural Andhra Pradesh. It predicts early risk signals from vitals such as blood pressure, random blood sugar, temperature, SpO2, respiratory rate, pulse, height, weight, and BMI.

It is not a final diagnosis system. Results must be reviewed by qualified medical staff.

## Model Stack

- Primary: XGBoost binary classifiers for condition-specific screening.
- Fallback: XGBoost multiclass classifier for broad triage.
- Conditions: Hypertension / CVD, Diabetes, Fever / Infection, Respiratory, General / Other.
- Feature builder: `backend.ml.train_xgboost_primary.build_feature_frame`.

## Dataset

- Source file: `Dataset for Disease Tracking.xlsx`.
- Cleaned training rows: 9,101.
- Features: 60.
- Patient-grouped split:
  - Train rows: 5,825.
  - Validation rows: 1,459.
  - Test rows: 1,817.

## Current Performance

Condition-specific clean subset balanced accuracy:

- Hypertension / CVD: 89.42%.
- Diabetes: 92.57%.
- Fever / Infection: 97.43%.
- Respiratory: 91.64%.

Important limitation: all-row binary balanced accuracy is lower, around 59.78%, because condition-specific classifiers intentionally benchmark positives against clean negatives. Multiclass fallback accuracy is 56.47%, balanced accuracy 58.61%, macro F1 55.35%.

The defensible claim is: condition-specific screening models exceed 80% balanced accuracy on clean clinically relevant subsets. The current multiclass fallback does not yet meet an 80% clinical validation threshold.

## Fairness Checks

The current dataset includes gender, age, district, and facility type features. A formal fairness report must be generated before clinical deployment:

- Performance by gender.
- Performance by age group.
- Performance by district.
- False-negative rate for high-risk groups.
- Calibration by condition.

## Calibration

Current confidence values are model probabilities plus clinical rule overrides. They are useful for triage ranking but should not be interpreted as calibrated clinical probabilities until isotonic or Platt calibration is added and validated.

## External Validation

Not complete. Before deployment, validate with a separate clinical dataset from a pilot district, reviewed by medical officers.

## Known Risks

- Missing vitals reduce reliability.
- Dataset labels are mapped from complaints and clinical rules, not always confirmed diagnoses.
- Multiclass performance is below competition-grade clinical accuracy.
- Model cannot replace physician judgment.

## Recommended Next Model Work

1. Add confirmed diagnosis labels.
2. Train separate models per screening pathway.
3. Add calibration curves and Brier score.
4. Add fairness report generation.
5. Validate on a held-out pilot-district dataset.
