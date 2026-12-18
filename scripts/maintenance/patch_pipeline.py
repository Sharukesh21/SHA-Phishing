import os

file_path = 'ml_service/mlops/pipeline.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old_extract = '''            f = URLFeatureExtractor.extract_features(row["url"])
            if f:
                features_list.append(f)'''
                
new_extract = '''            f = URLFeatureExtractor.extract_features(row["url"])
            if f:
                features_list.append(list(f.values()))'''

content = content.replace(old_extract, new_extract)
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Pipeline patched to extract dict values correctly.")
