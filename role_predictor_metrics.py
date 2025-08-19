import pandas as pd
import numpy as np

from google.cloud import bigquery
from sklearn.metrics import classification_report
from collections import defaultdict

#%% Functions
def query_bigquery_db(query):
    client = bigquery.Client()
    query_job = client.query(query)
    return query_job

def soft_accuracy(y_true, y_pred, similar_roles):
    correct = 0
    for true, pred in zip(y_true, y_pred):
        if true == pred:
            correct += 1
        elif true in similar_roles and pred in similar_roles[true]:
            correct += 0.5  # half credit for close-enough roles
    return correct / len(y_true)

def get_similarity_score(true, pred, similar_roles, partial_credit=0.5):
    if true == pred:
        return 1.0
    elif pred in similar_roles.get(true, []):
        return partial_credit
    return 0.0

def soft_macro_f1(y_true, y_pred, similar_roles, partial_credit=0.5):
    class_set = set(y_true) | set(y_pred)
    tp = defaultdict(float)
    fp = defaultdict(float)
    fn = defaultdict(float)

    for true, pred in zip(y_true, y_pred):
        score = get_similarity_score(true, pred, similar_roles, partial_credit)
        if score > 0:
            tp[true] += score
            if score < 1.0:
                # Partial match, still counted as some FP
                fp[pred] += (1 - score)
                fn[true] += (1 - score)
        else:
            fp[pred] += 1
            fn[true] += 1

    f1s = []
    for cls in class_set:
        precision = tp[cls] / (tp[cls] + fp[cls]) if (tp[cls] + fp[cls]) > 0 else 0
        recall = tp[cls] / (tp[cls] + fn[cls]) if (tp[cls] + fn[cls]) > 0 else 0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0
        f1s.append(f1)

    return sum(f1s) / len(f1s)

#%% Variables

experiment_folder = 'llm_work_history'
path_to_input = 'C:/Users/garic/OneDrive/Escritorio/product_analytics/aiml_2483/output/' + experiment_folder + '/predicted_talent_roles.csv'
path_to_output = 'C:/Users/garic/OneDrive/Escritorio/product_analytics/aiml_2483/output/' + experiment_folder + '/classification_report.xlsx'

df = pd.read_csv(path_to_input)
df = df[df['real_role_name'] != 'Other']

y_true = df['real_role_name']
y_pred = df['predicted_role_name']

similar_roles = query_bigquery_db(query = """
SELECT job_role, STRING_AGG(talent_role, ", ") AS similar_roles
FROM `andela-data-lake.data_science.matcher_role_mapping`
GROUP BY job_role;
""")
similar_roles = similar_roles.to_dataframe()

similarity_dict = {}
for _, row in similar_roles.iterrows():
    job_role = row['job_role'].strip()
    if pd.notna(row['similar_roles']):
        similar_list = [r.strip() for r in row['similar_roles'].split(',') if r.strip()]
        similarity_dict[job_role] = similar_list
    else:
        similarity_dict[job_role] = []

#%% Metrics

# Soft accuracy
score = soft_accuracy(y_true, y_pred, similarity_dict)
print(f"Soft Accuracy: {score:.3f}")

# Soft f1-score
soft_f1 = soft_macro_f1(y_true, y_pred, similarity_dict)
print(f"Soft Macro-F1: {soft_f1:.3f}")

#Classic report
report = classification_report(y_true, y_pred, zero_division=np.nan, output_dict=True)
classification_report_df = pd.DataFrame(report).transpose()

#%% Saving results

# Save to local file
classification_report_df.to_excel(path_to_output, index=True)
# print(report)
