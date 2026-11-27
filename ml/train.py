"""Train and compare models on KDDTrain+ only.

Owner: Person 1 (AI/ML).
Run: python -m ml.train

Plan:
1. Load KDDTrain+ (never KDDTest+ here).
2. Stratified train/validation split (random_state=RANDOM_STATE).
3. For each model, build Pipeline([("preprocess", build_preprocessor()), ("model", ...)]).
   - Logistic Regression
   - Random Forest
   - XGBoost
4. Compare on the validation split (F1, Recall, FPR).
5. Tune the detection threshold on the validation split, not on KDDTest+.
6. Refit the selected pipeline, then save:
   - models/pipeline.joblib
   - models/config.json   (selected model + threshold)
   - models/schema.json   (41 features + dtypes)
7. Bonus: same flow for 5-class -> models/multiclass_pipeline.joblib
"""


def main() -> None:
    # TODO(Person 1): implement the training flow described above.
    raise NotImplementedError("TODO: implement training")


if __name__ == "__main__":
    main()
