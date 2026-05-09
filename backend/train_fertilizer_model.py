import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import pickle

# Load dataset
data = pd.read_csv("../dataset/Fertilizer Prediction.csv")

# Encode text columns
le_soil = LabelEncoder()
le_crop = LabelEncoder()
le_fert = LabelEncoder()

data["Soil Type"] = le_soil.fit_transform(data["Soil Type"])
data["Crop Type"] = le_crop.fit_transform(data["Crop Type"])
data["Fertilizer Name"] = le_fert.fit_transform(data["Fertilizer Name"])

# Features
X = data.drop("Fertilizer Name", axis=1)
y = data["Fertilizer Name"]

# Model
model = RandomForestClassifier()
model.fit(X, y)

# Save everything
pickle.dump((model, le_soil, le_crop, le_fert), open("fert_model.pkl", "wb"))

print("Model Ready ✅")