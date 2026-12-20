
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
import joblib
import os

# Dataset load karna
data = pd.read_csv("Crop_recommendation.csv")

# Input aur output alag karna
X = data.drop("label", axis=1)
y = data["label"]

# Training aur testing data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Model banana aur train karna
model = RandomForestClassifier(random_state=42)
model.fit(X_train, y_train)

# Model check karna
predictions = model.predict(X_test)
accuracy = accuracy_score(y_test, predictions)

print("Model training successful!")
print("Accuracy:", accuracy * 100)

# Trained model save karna
joblib.dump(model, "crop_model.pkl")

print("Model saved successfully!")
