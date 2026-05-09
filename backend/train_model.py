import pandas as pd
import pickle
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestRegressor
import os

BASE_PATH = os.path.dirname(os.path.abspath(__file__))

# dataset path
data_path = os.path.join(BASE_PATH, "..", "dataset", "yield_df.csv")

df = pd.read_csv(data_path)

# encoders
le_area = LabelEncoder()
le_item = LabelEncoder()

df["Area"] = le_area.fit_transform(df["Area"])
df["Item"] = le_item.fit_transform(df["Item"])

# features
X = df[["Area","Item","Year","average_rain_fall_mm_per_year","pesticides_tonnes","avg_temp"]]
y = df["hg/ha_yield"]

# model
model = RandomForestRegressor()
model.fit(X, y)

# save files
pickle.dump(model, open(os.path.join(BASE_PATH, "crop_model.pkl"), "wb"))
pickle.dump(le_area, open(os.path.join(BASE_PATH, "le_area.pkl"), "wb"))
pickle.dump(le_item, open(os.path.join(BASE_PATH, "le_item.pkl"), "wb"))

print("🔥 Model + Encoders Saved Successfully")