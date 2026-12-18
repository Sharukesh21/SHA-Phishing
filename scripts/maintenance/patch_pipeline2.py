import os

file_path = 'ml_service/mlops/pipeline.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_extract = '''            f = URLFeatureExtractor.extract_features(row["url"])
            if f:
                features_list.append(list(f.values()))'''
                
new_extract = '''            f = URLFeatureExtractor.extract_features(row["url"])
            if f:
                # Remove string/categorical features before converting to numeric array
                numeric_f = {k: v for k, v in f.items() if isinstance(v, (int, float, bool))}
                features_list.append(list(numeric_f.values()))'''

content = content.replace(old_extract, new_extract)
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Pipeline patched to filter numeric values.")
