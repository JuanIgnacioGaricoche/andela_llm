from google.cloud import storage
from job_requirements_builder.settings import BUCKET_NAME
import logging
import json
import time
from google.cloud import storage
from google.auth.exceptions import DefaultCredentialsError
from functools import wraps
import random
from job_requirements_builder.settings import ENV_NAME
def upload_to_gcp(source_file_name, destination_blob_name):
    """Uploads a file to the GCP bucket."""
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(BUCKET_NAME)
        # Incorporate ENV_NAME into the folder name inside the destination_blob_name
        destination_blob_name = destination_blob_name.replace('job_requirements_builder', f'job_requirements_builder/{ENV_NAME}')
        blob = bucket.blob(destination_blob_name)
        blob.upload_from_filename(source_file_name)
        logging.info(f"File {source_file_name} uploaded to {destination_blob_name}.")
    except Exception as e:
        logging.error(f"Error uploading file to GCP: {e}")

def load_json_from_gcs(key):
    gcs_client = storage.Client()

    try:
        bucket = gcs_client.bucket(BUCKET_NAME)
        # Incorporate ENV_NAME into the folder name inside the key
        key = key.replace('job_requirements_builder', f'job_requirements_builder/{ENV_NAME}')
        blob = bucket.blob(key)
        data = blob.download_as_string()
        return json.loads(data)
    except DefaultCredentialsError:
        print("Credentials not available")
        return None

def retry_with_backoff(max_retries=5, base_delay=1, max_jitter=1, exceptions=(Exception,)):
    """
    Decorator to retry a function with exponential backoff on specified exceptions.

    Args:
        max_retries (int): Maximum number of retry attempts.
        base_delay (float): Base delay in seconds (multiplied by 2^attempt).
        max_jitter (float): Maximum random jitter in seconds to add to delay.
        exceptions (tuple): Exceptions to catch and retry on.
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_retries - 1:  # Last attempt
                        print(f"Failed after {max_retries} attempts in {func.__name__}: {e}")
                        raise  # Re-raise after exhausting retries
                    wait_time = (base_delay * (2 ** attempt)) + random.uniform(0, max_jitter)
                    print(f"Error in {func.__name__}: {e}. Retrying in {wait_time:.2f} seconds... "
                          f"(Attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)

        return wrapper

    return decorator
