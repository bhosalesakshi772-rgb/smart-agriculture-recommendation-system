import pandas as pd
import pickle
import os
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier

# 📂 BASE PATH
BASE_PATH = os.path.dirname(os.path.abspath(__file__))

# 🔥 CORRECT PATH (go outside backend)
file_path = os.path.join(BASE_PATH, "..", "dataset", "crop.csv")
file_path = os.path.abspath(file_path)

print("📂 Checking path:", file_path)

# ❌ If file not found → clear message
if not os.path.exists(file_path):
    print("❌ File NOT found! Check path again.")
    exit()

# ✅ Load dataset
df = pd.read_csv(file_path)

print("✅ Dataset Loaded!")

# 🎯 Features & Target
X = df.drop("label", axis=1)
y = df["label"]

# ✂️ Split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# 🌲 Model
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# 📊 Accuracy
accuracy = model.score(X_test, y_test)

# 🔥 FIX (define first)
accuracy_percent = round(accuracy * 100, 2)

print("📊 Accuracy:", accuracy_percent, "%")

# 💾 Save Model
model_path = os.path.join(BASE_PATH, "crop_model.pkl")
pickle.dump(model, open(model_path, "wb"))

print("🌱 Model Saved Successfully!")

# ---------------- SAVE ACCURACY ----------------
import json

accuracy_path = os.path.join(BASE_PATH, "accuracy.json")

with open(accuracy_path, "w") as f:
    json.dump({"accuracy": accuracy_percent}, f)

print("📁 Accuracy Saved Successfully!")