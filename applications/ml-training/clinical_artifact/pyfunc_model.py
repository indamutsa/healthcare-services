"""MLflow pyfunc wrapper that owns schema checks, preprocessing and probability output."""

import mlflow.pyfunc

from .probability import positive_class_probability, validate_schema


class AdverseEventProbabilityModel(mlflow.pyfunc.PythonModel):
    """
    Wraps a fitted scikit-learn Pipeline (imputer, scaler, classifier).

    predict() takes raw feature rows and returns P(adverse event) for each row.
    Serving therefore never has to know about preprocessing or class labels.
    """

    def __init__(self, pipeline, feature_names, positive_label=1):
        self.pipeline = pipeline
        self.feature_names = list(feature_names)
        self.positive_label = positive_label

    def predict(self, context, model_input, params=None):
        frame = validate_schema(model_input, self.feature_names)
        return positive_class_probability(self.pipeline, frame, self.positive_label)
