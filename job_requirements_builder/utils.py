from google.cloud import storage
from job_requirements_builder.settings import BUCKET_NAME
import logging


def upload_to_gcp(source_file_name, destination_blob_name):
    """Uploads a file to the GCP bucket."""
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(BUCKET_NAME)
        blob = bucket.blob(destination_blob_name)
        blob.upload_from_filename(source_file_name)
        logging.info(f"File {source_file_name} uploaded to {destination_blob_name}.")
    except Exception as e:
        logging.error(f"Error uploading file to GCP: {e}")
