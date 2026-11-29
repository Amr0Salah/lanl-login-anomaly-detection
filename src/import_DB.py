import glob
import os

import kagglehub
import pandas as pd

# Download latest version (cached after the first run)
path = kagglehub.dataset_download("jancsg/cybersecurity-suspicious-web-threat-interactions")
print("Path to dataset files:", path)

# Find the CSV file inside the downloaded folder and load it into a DataFrame
csv_file = glob.glob(os.path.join(path, "*.csv"))[0]
df = pd.read_csv(csv_file, parse_dates=["creation_time", "end_time", "time"])

print("Shape:", df.shape)
print(df.head())
